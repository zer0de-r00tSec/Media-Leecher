"""Login-Fenster: echte Login-Seite in einem Wegwerf-Browser im RAM des Hosts, bedient vom Geraet aus.

Ablauf:
  1. Geraet oeffnet WebSocket /api/login/ws?sid=instagram und schickt seine Bildschirmgroesse
     und (falls vorhanden) seinen bisherigen Login mit.
  2. Der Host startet Chromium mit leerem Profil in /dev/shm, laedt die Login-Seite und
     schickt Bilder (Screencast). Tippen, Wischen und Tastatur kommen vom Geraet zurueck.
  3. Sobald der Login-Cookie da ist und die Login-Seite verlassen wurde (auch nach 2FA),
     gehen nur die Cookies dieses Dienstes ans Geraet. Browser und Profil werden geloescht.
  Rueckkehrer: Ist der mitgeschickte Login noch gueltig, leitet die Plattform von der Login-Seite
  weiter, das wird erkannt und das Fenster schliesst sich sofort von selbst.

Nichts wird auf der Platte gespeichert, Passwoerter laufen nur durch den Browser im RAM.
"""
import asyncio
import base64
import os
import re
import shutil
import time
from pathlib import Path

from fastapi import WebSocket, WebSocketDisconnect

from . import config, services

BROWSERS = config.BASE / ".browsers"  # Chromium fuer das Login-Fenster (einmalig ~150 MB)
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(BROWSERS))

LOGIN_PATH = re.compile(r"login|log_in|signin|sign_in|/flow/|checkpoint|challenge|two_factor|2fa|auth|consent|"
                        r"accounts\.google|recover|verify|captcha", re.I)
MAX_SECONDS = 15 * 60
UA_MOBILE = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
             "Chrome/131.0.0.0 Mobile Safari/537.36")
UA_DESKTOP = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/131.0.0.0 Safari/537.36")

STATE = {"installing": False, "install_error": None, "active": 0}


def _executable() -> str | None:
    """Eigener Chromium, sonst ein vorhandener Chrome/Chromium auf dem System."""
    if exe := config.SETTINGS.get("login_browser"):
        return exe
    if _own_chromium():
        return None  # Playwright findet ihn selbst
    for p in ("/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome", "/snap/bin/chromium",
              os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
              os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe")):
        if Path(p).exists():
            return p
    return None


def ready() -> bool:
    return bool(_executable()) or _own_chromium()


def _own_chromium() -> bool:
    """Von Playwright geladener Chromium (Linux, Windows oder macOS)."""
    return any(BROWSERS.glob("chromium-*/chrome-*/chrome")) or any(BROWSERS.glob("chromium-*/chrome-*/chrome.exe")) \
        or any(BROWSERS.glob("chromium-*/chrome-mac*/*.app"))


async def ensure_browser() -> None:
    """Laedt Chromium beim ersten Mal herunter (in den App-Ordner, nicht ins Home)."""
    if ready() or STATE["installing"]:
        return
    STATE["installing"], STATE["install_error"] = True, None
    try:
        import sys

        proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "playwright", "install", "chromium",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
            env={**os.environ, "PLAYWRIGHT_BROWSERS_PATH": str(BROWSERS)})
        out, _ = await proc.communicate()
        if proc.returncode != 0:
            STATE["install_error"] = out.decode(errors="replace")[-400:]
    finally:
        STATE["installing"] = False


def _netscape(cookies: list[dict], sid: str) -> str:
    doms = services.SERVICES[sid]["domains"]
    lines = []
    for c in cookies:
        host = c["domain"]
        if not any(host.lstrip(".") == d or host.endswith("." + d) for d in doms):
            continue
        exp = int(c.get("expires") or 0)
        lines.append("\t".join([host, "TRUE" if host.startswith(".") else "FALSE", c.get("path") or "/",
                                "TRUE" if c.get("secure") else "FALSE", str(max(exp, 0)), c["name"], c["value"]]))
    return "\n".join(lines)


def _parse_netscape(text: str) -> list[dict]:
    out = []
    for line in (text or "").splitlines():
        if line.startswith("#HttpOnly_"):
            line = line[10:]
        elif not line or line.startswith("#"):
            continue
        p = line.split("\t")
        if len(p) != 7:
            continue
        exp = int(p[4]) if p[4].lstrip("-").isdigit() else 0
        c = {"name": p[5], "value": p[6], "domain": p[0], "path": p[2] or "/", "secure": p[3] == "TRUE"}
        if exp > 0:
            c["expires"] = exp
        out.append(c)
    return out


# Sichtbare Eingabefelder der Login-Seite finden. Das Geraet baut daraus ein echtes Formular,
# damit Passwort-Manager (iCloud-Schluesselbund, Bitwarden, Firefox …) ausfuellen koennen.
FIELDS_JS = """() => {
  const ok = ['text','email','tel','password','number','search'];
  const out = [];
  for (const el of document.querySelectorAll('input, textarea')) {
    const t = (el.type || 'text').toLowerCase();
    if (el.tagName === 'INPUT' && !ok.includes(t)) continue;
    if (el.disabled || el.readOnly) continue;
    const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
    if (r.width < 4 || r.height < 4 || cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity === 0) continue;
    if (!el.dataset.mlIdx) el.dataset.mlIdx = Math.random().toString(36).slice(2, 10);
    let label = el.getAttribute('aria-label') || el.placeholder || (el.labels && el.labels[0] && el.labels[0].innerText) || '';
    out.push({id: el.dataset.mlIdx, type: t, name: el.name || '', ac: el.autocomplete || '',
              label: label.trim().replace(/\\s+/g, ' ').slice(0, 80), im: el.inputMode || '', filled: !!el.value});
  }
  return out;
}"""


async def _fields(page) -> list[dict]:
    out = []
    for fi, fr in enumerate(page.frames[:6]):
        try:
            for f in await fr.evaluate(FIELDS_JS):
                f["id"] = f"{fi}:{f['id']}"
                out.append(f)
        except Exception:
            pass
    return out[:6]


async def _fill(page, values: dict, submit: bool) -> None:
    last = None
    frames = page.frames
    for fid, val in values.items():
        try:
            fi, idx = fid.split(":", 1)
            loc = frames[int(fi)].locator(f'[data-ml-idx="{idx}"]')
            await loc.fill(str(val)[:500], timeout=3000)
            last = loc
        except Exception:
            pass
    if submit and last is not None:
        try:
            await last.press("Enter", timeout=3000)
        except Exception:
            pass


def _logged_in(cookies: list[dict], sid: str) -> bool:
    names = set(services.SERVICES[sid]["login_cookies"])
    now = time.time()
    doms = services.SERVICES[sid]["domains"]
    for c in cookies:
        if c["name"] in names and c.get("value") and any(c["domain"].lstrip(".").endswith(d) for d in doms):
            exp = c.get("expires") or -1
            if exp == -1 or exp > now:
                return True
    return False


# ---------------------------------------------------------------------------
# Sitzungen: Der Wegwerf-Browser lebt unabhaengig von der Verbindung zum Geraet.
# iOS trennt die Verbindung, sobald man fuer den 2FA-Code kurz in eine andere App wechselt
# oder die Seite neu laedt. Mit dem Sitzungs-Token haengt sich das Geraet wieder an.
# ---------------------------------------------------------------------------
DETACHED_GRACE = 5 * 60   # so lange wartet eine Sitzung ohne Geraet
RESULT_KEEP = 3 * 60      # fertige Cookies hoechstens so lange im RAM, falls das Geraet gerade weg war

CONSENT = re.compile(
    r"(optionale|nicht (unbedingt )?(notwendige|erforderliche)|zus[äa]tzliche).{0,20}(cookies )?ablehnen|"
    r"^alle ablehnen$|^ablehnen$|nur (notwendige|erforderliche|essenzielle)|"
    r"(decline|reject|refuse).{0,25}(optional|non-essential|additional|all)|"
    r"only allow essential|(essential|necessary) (cookies )?only|^reject all$", re.I)
SUBMIT = re.compile(r"^(weiter|anmelden|einloggen|bestätigen|best[äa]tigen|senden|absenden|log ?in|sign ?in|next|"
                    r"continue|confirm|submit|verify|überprüfen)$", re.I)

SESSIONS: dict[str, "Session"] = {}


class Session:
    def __init__(self, sid: str, hello: dict):
        import secrets

        self.token = secrets.token_urlsafe(16)
        self.sid, self.hello = sid, hello
        self.ws: WebSocket | None = None
        self.page = None
        self.ctx = None
        self.cdp = None
        self.w = max(320, min(int(hello.get("w", 390)), 1280))
        self.h = max(480, min(int(hello.get("h", 720)), 1000))
        self.done = False          # Browser ist fertig (Erfolg, Abbruch oder Zeit)
        self.result: dict | None = None
        self.fields: list = []
        self.status = ""
        self.last_frame: dict | None = None
        self.detached_at = time.time()
        self.started = time.time()
        self.task: asyncio.Task | None = None

    async def send(self, msg: dict) -> None:
        if msg.get("type") == "frame":
            self.last_frame = msg
        elif msg.get("type") == "fields":
            self.fields = msg["fields"]
        elif msg.get("type") == "status":
            self.status = msg.get("text", "")
        ws = self.ws
        if ws is None:
            return
        try:
            await ws.send_json(msg)
        except Exception:
            self.ws = None
            self.detached_at = time.time()

    async def attach(self, ws: WebSocket) -> None:
        old, self.ws = self.ws, ws
        if old is not None and old is not ws:
            try:
                await old.close()
            except Exception:
                pass
        await self.send({"type": "session", "token": self.token})
        if self.result:
            await self.send(self.result)
            return
        if self.status:
            await self.send({"type": "status", "text": self.status})
        if self.last_frame:
            await self.send(self.last_frame)
        await self.send({"type": "fields", "fields": self.fields})

    def close(self) -> None:
        self.done = True
        if self.task and not self.task.done():
            self.task.cancel()


MAX_SESSIONS = 3  # Login-Fenster gleichzeitig (jedes Geraet hoechstens eins)


async def session(ws: WebSocket, owner: str) -> None:
    await ws.accept()
    hello = await ws.receive_json()
    sid = hello.get("sid")
    if sid not in services.SERVICES:
        await ws.send_json({"type": "error", "text": "Unbekannter Dienst"})
        return await ws.close()

    sess = SESSIONS.get(hello.get("resume") or "")
    # Weitermachen nur mit der EIGENEN Sitzung (gleiches Geraet), nie mit der eines anderen
    if sess and (sess.owner != owner or sess.sid != sid or (sess.done and not sess.result)):
        sess = None
    if sess is None:
        # Pro Geraet ein Login-Fenster: ein altes eigenes wird beendet, fremde bleiben unberuehrt
        for old in list(SESSIONS.values()):
            if old.owner == owner:
                old.close()
                SESSIONS.pop(old.token, None)
        if sum(1 for x in SESSIONS.values() if not x.done) >= MAX_SESSIONS:
            await ws.send_json({"type": "error", "text": "Gerade sind schon mehrere Login-Fenster offen. Bitte kurz warten."})
            return await ws.close()
        sess = Session(sid, hello)
        sess.owner = owner
        SESSIONS[sess.token] = sess
        sess.task = asyncio.ensure_future(_run(sess))
    await sess.attach(ws)

    try:
        while True:
            msg = await ws.receive_json()
            if msg.get("type") == "cancel":
                sess.result = None
                sess.close()
                break
            if msg.get("type") == "ack":  # Geraet hat die Cookies gespeichert, sofort vergessen
                sess.result = None
                SESSIONS.pop(sess.token, None)
                break
            if sess.page is not None and not sess.done:
                await _input(sess, msg)
    except (WebSocketDisconnect, RuntimeError):
        pass
    except Exception:
        pass
    finally:
        if sess.ws is ws:
            sess.ws = None
            sess.detached_at = time.time()


async def _auto_consent(page) -> None:
    """Cookie-Banner: nur notwendige Cookies erlauben (optionale ablehnen)."""
    for fr in page.frames[:4]:
        try:
            btn = fr.get_by_role("button", name=CONSENT).first
            if await btn.count() and await btn.is_visible():
                await btn.click(timeout=1500)
                return
        except Exception:
            pass


async def _run(sess: Session) -> None:
    from playwright.async_api import async_playwright

    sid, hello = sess.sid, sess.hello
    if not ready():
        await sess.send({"type": "status", "text": "Login-Browser wird einmalig eingerichtet (ca. 150 MB) …"})
        await ensure_browser()
        if not ready():
            await sess.send({"type": "error", "text": "Login-Browser konnte nicht eingerichtet werden. "
                             + (STATE["install_error"] or "")})
            sess.done = True
            return

    s = services.SERVICES[sid]
    w, h = sess.w, sess.h
    mobile = bool(hello.get("mobile", True))
    workdir = config.make_workdir()
    seeded = _parse_netscape(hello.get("cookies", ""))
    env = {**os.environ, "TMPDIR": str(workdir), "HOME": str(workdir)}  # Profil des Browsers landet im RAM

    async with async_playwright() as pw:
        ctx = None
        try:
            await sess.send({"type": "status", "text": f"Öffne {s['label']} …"})
            # Profil ausdruecklich im RAM-Arbeitsordner, wird danach komplett geloescht
            ctx = await pw.chromium.launch_persistent_context(
                str(workdir / "profile"), executable_path=_executable(), headless=True, env=env,
                args=["--disable-blink-features=AutomationControlled", "--no-first-run", "--disable-dev-shm-usage",
                      f"--disk-cache-dir={workdir}/cache"],
                viewport={"width": w, "height": h}, device_scale_factor=1, is_mobile=mobile, has_touch=mobile,
                user_agent=UA_MOBILE if mobile else UA_DESKTOP, locale="de-DE")
            sess.ctx = ctx
            await ctx.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined})")
            if seeded:
                try:
                    await ctx.add_cookies(seeded)
                except Exception:
                    pass
            page = ctx.pages[0] if ctx.pages else await ctx.new_page()

            async def start_cast(pg):
                if sess.cdp:
                    try:
                        await sess.cdp.send("Page.stopScreencast")
                    except Exception:
                        pass
                cdp = await ctx.new_cdp_session(pg)
                sess.cdp, sess.page = cdp, pg

                async def on_frame(ev):
                    try:
                        await cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})
                    except Exception:
                        pass
                    await sess.send({"type": "frame", "data": ev["data"], "url": pg.url})

                cdp.on("Page.screencastFrame", lambda ev: asyncio.ensure_future(on_frame(ev)))
                await cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 60,
                                                        "maxWidth": w, "maxHeight": h, "everyNthFrame": 1})

            ctx.on("page", lambda pg: asyncio.ensure_future(start_cast(pg)))  # Popups (z. B. Google-Login)
            await start_cast(page)
            try:
                await page.goto(s["login_url"], wait_until="domcontentloaded", timeout=30000)
            except Exception:
                pass
            await sess.send({"type": "status", "text": ""})

            sig, stable, seen_cookie = None, 0, None
            while not sess.done:
                await asyncio.sleep(1)
                now = time.time()
                if now - sess.started > MAX_SECONDS:
                    await sess.send({"type": "error", "text": "Zeit abgelaufen (15 Min). Bitte neu starten."})
                    break
                if sess.ws is None and now - sess.detached_at > DETACHED_GRACE:
                    break  # Geraet kommt nicht zurueck
                pg = sess.page
                try:
                    await _auto_consent(pg)
                    fl = await _fields(pg)
                    key = [(f["id"], f["type"]) for f in fl]
                    if key != sig:
                        sig = key
                        await sess.send({"type": "fields", "fields": fl})
                    cookies = await ctx.cookies()
                    url = pg.url
                except Exception:
                    continue
                on_login_page = bool(LOGIN_PATH.search(url)) or url in ("about:blank", "")
                if _logged_in(cookies, sid):
                    seen_cookie = seen_cookie or now
                    stable = stable + 1 if not on_login_page else 0
                    # Fertig, wenn die Login-Seite verlassen ist (2 s stabil), oder der Login-Cookie
                    # schon 6 s da ist, auch wenn die Adresse noch nach Login aussieht (z. B. Zwischenseiten).
                    if stable >= 2 or now - seen_cookie >= 6:
                        await sess.send({"type": "status", "text": "Eingeloggt ✓"})
                        sess.result = {"type": "done", "cookies": _netscape(cookies, sid),
                                       "returning": bool(seeded) and now - sess.started < 15}
                        await sess.send(sess.result)
                        break
                else:
                    stable, seen_cookie = 0, None
        except asyncio.CancelledError:
            pass
        except Exception as e:
            await sess.send({"type": "error", "text": f"Login-Fenster fehlgeschlagen: {e.__class__.__name__}: {str(e)[:200]}"})
        finally:
            sess.done = True
            sess.page = None
            if ctx:
                try:
                    await ctx.close()
                except Exception:
                    pass
            config.remove_workdir(workdir)
            shutil.rmtree(workdir, ignore_errors=True)

    # Ergebnis kurz aufheben, falls das Geraet gerade weg war (App-Wechsel), dann vergessen
    if sess.result:
        end = time.time() + RESULT_KEEP
        while sess.result and time.time() < end:
            await asyncio.sleep(1)
        sess.result = None
    SESSIONS.pop(sess.token, None)
    if sess.ws is not None:
        try:
            await sess.ws.close()
        except Exception:
            pass


async def _fill_and_submit(sess: Session, values: dict) -> None:
    """Felder fuellen, dann genau EINMAL absenden: Absende-Knopf des Formulars, sonst ein
    "Weiter/Anmelden/Bestaetigen"-Knopf, sonst Enter."""
    page = sess.page
    await _fill(page, values, False)
    fid = list(values)[-1]
    try:
        fi, idx = fid.split(":", 1)
        fr = page.frames[int(fi)]
        field = fr.locator(f'[data-ml-idx="{idx}"]')
        btn = fr.locator(f'form:has([data-ml-idx="{idx}"]) [type=submit]').first
        if not (await btn.count() and await btn.is_visible()):
            btn = fr.get_by_role("button", name=SUBMIT).first
        if await btn.count() and await btn.is_visible() and await btn.is_enabled():
            await btn.click(timeout=3000)
        else:
            await field.press("Enter", timeout=3000)
    except Exception:
        try:
            await page.keyboard.press("Enter")
        except Exception:
            pass


async def _input(sess: Session, msg: dict) -> None:
    page, w, h = sess.page, sess.w, sess.h
    t = msg.get("type")
    try:
        if t == "fill" and isinstance(msg.get("values"), dict) and msg["values"]:
            asyncio.ensure_future(_fill_and_submit(sess, msg["values"]))
        elif t == "tap":
            await page.mouse.click(msg["x"] * w, msg["y"] * h)
        elif t == "scroll":
            await page.mouse.move(msg.get("x", .5) * w, msg.get("y", .5) * h)
            await page.mouse.wheel(0, msg["dy"] * h)
        elif t == "text":
            await page.keyboard.insert_text(msg["text"][:500])
        elif t == "key" and msg.get("key") in ("Backspace", "Enter", "Tab", "Escape", "ArrowLeft", "ArrowRight", "Delete"):
            await page.keyboard.press(msg["key"])
        elif t == "back":
            await page.go_back()
        elif t == "reload":
            await page.reload()
    except Exception:
        pass
