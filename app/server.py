"""Media-Leecher: kleine lokale Web-App, der PC ist nur Durchreiche. Start: ./start.sh

Zwei Ports:
  port   (Standard 8765)  HTTPS: die eigentliche App
  port-1 (Standard 8764)  HTTP:  nur Einrichtungsseite zum Installieren des Zertifikats (kein Zugriff auf die App)
"""
import socket
from pathlib import Path
from urllib.parse import urlparse

from fastapi import Depends, FastAPI, HTTPException, Request, WebSocket
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import config, downloader, services, updates

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Media-Leecher", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")

# Optionales Modul "Ganze Profile", wird eingehaengt, wenn vorhanden.
try:
    from profile_downloader.router import router as profile_router  # type: ignore

    app.include_router(profile_router)  # schuetzt seine API selbst per require_key
    HAS_PROFILE = True
except ImportError:
    HAS_PROFILE = False
except Exception as e:  # Modul vorhanden, aber nicht passend zu dieser Version
    if config.SETTINGS.get("debug"):
        print(f"  Hinweis: Profil-Modul nicht geladen ({e})")
    HAS_PROFILE = False

PORT = int(config.SETTINGS["port"])
HELPER_PORT = PORT - 1


class DownloadIn(BaseModel):
    url: str
    cookies: str = ""  # Netscape-Text vom Client, wird nur im Arbeitsordner (RAM) abgelegt
    mode: str = "av"   # "av" = Bild + Ton, "audio" = nur Ton


def _public(job: dict) -> dict:
    return {k: job[k] for k in ("id", "url", "platform", "state", "error", "started", "finished", "mode")} | {
        "log": job["log"][-30:],
        "files": [{"name": f["name"], "size": f["size"]} for f in job["files"]],
        "expires": (job["finished"] + config.TTL) if job["finished"] else None,
    }


@app.middleware("http")
async def device_cookie(request: Request, call_next):
    """Jeder Browser bekommt eine eigene, zufaellige Geraete-ID. Damit sieht ein Kumpel mit demselben
    Link nur seine eigenen Auftraege, nie deine Dateien, Logins oder Login-Fenster."""
    import secrets as _s

    dev = request.cookies.get("dev") or ""
    new = len(dev) < 16
    request.state.dev = _s.token_urlsafe(18) if new else dev
    resp = await call_next(request)
    if new:
        resp.set_cookie("dev", request.state.dev, max_age=60 * 60 * 24 * 400, samesite="strict",
                        httponly=True, secure=True, path="/")
    return resp


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    key = request.query_params.get("key")
    if key:
        # Schluessel aus dem QR-Code/Link merken und aus der Adresszeile entfernen
        resp = RedirectResponse("/", status_code=303)
        resp.set_cookie("key", key, max_age=60 * 60 * 24 * 365, samesite="lax", httponly=True, secure=True)
        return resp
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/manifest.webmanifest")
def manifest():
    return FileResponse(STATIC / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/sw.js")
def service_worker():
    return FileResponse(STATIC / "sw.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/share")
def share_target(request: Request, url: str = "", text: str = "", title: str = ""):
    """Ziel fuer 'Teilen' am Handy (installierte App bzw. iOS-Kurzbefehl). Nimmt den ersten Link aus url/text.

    Der iOS-Kurzbefehl haengt den Link einfach unkodiert an "?url=" an (eine einzige Aktion, kein
    "URL codieren"). Deshalb wird alles nach "url=" als Link genommen, auch mit eigenem ? und &."""
    import re
    from urllib.parse import quote, unquote

    raw = request.url.query
    i = raw.find("url=")
    if i != -1 and raw[i + 4:].startswith(("http", "HTTP")) and not raw[i + 4:].lower().startswith("http%3a"):
        url = unquote(raw[i + 4:])
    m = re.search(r"https?://\S+", " ".join([url, text, title]))
    return RedirectResponse("/?link=" + quote(m.group(0) if m else ""), status_code=303)


def _faq_page():
    return FileResponse(STATIC / "faq.html", headers={"Cache-Control": "no-cache"})


def _faq_md():
    f = config.BASE / "FAQ.md"
    text = f.read_text(encoding="utf-8") if f.exists() else "# FAQ\n\nFAQ.md fehlt im App-Ordner."
    return Response(text, media_type="text/markdown; charset=utf-8", headers={"Cache-Control": "no-cache"})


@app.get("/extension.zip")
def extension_zip():
    """Die Begleit-Erweiterung (Ordner extension/) als ZIP, frisch gepackt im Speicher."""
    import io
    import zipfile

    buf = io.BytesIO()
    src = config.BASE / "extension"
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(src.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(src).as_posix())
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="media-leecher-login-bruecke.zip"'})


# FAQ ohne Schluessel lesbar (enthaelt nichts Persoenliches), auch auf der Einrichtungsseite
app.get("/faq")(_faq_page)
app.get("/faq.md")(_faq_md)


@app.get("/api/ping")
def ping():
    """Ohne Schluessel: damit die Einrichtungsseite pruefen kann, ob das Zertifikat vertraut wird."""
    return JSONResponse({"ok": True}, headers={"Access-Control-Allow-Origin": "*", "Cache-Control": "no-store"})


@app.get("/ca.crt")
def ca_crt():
    from . import certs

    return Response(certs.ca_der(), media_type="application/x-x509-ca-cert",
                    headers={"Content-Disposition": 'attachment; filename="media-leecher-ca.crt"'})


@app.get("/api/info", dependencies=[Depends(config.require_key)])
def info(request: Request):
    from . import certs

    host = request.url.hostname
    pub = config.SETTINGS.get("public_url") or ""
    via_proxy = bool(pub) and host == urlparse(pub).hostname
    return {"version": updates.CURRENT, "repo_url": updates.REPO_URL, "profile_module": HAS_PROFILE,
            "ttl_minutes": config.TTL // 60, "debug": bool(config.SETTINGS.get("debug")),
            "ios_shortcut": config.SETTINGS.get("ios_shortcut") or config.DEFAULTS["ios_shortcut"],
            "update": {k: updates.STATE[k] for k in ("latest", "update_available", "checked", "tools", "how", "error")},
            "ca_fingerprint": certs.ca_fingerprint(),
            # Hinter dem Proxy gibt es ein echtes Zertifikat: keine Einrichtungsseite, Teilen ueber die oeffentliche URL
            "setup_url": None if via_proxy else f"http://{host}:{HELPER_PORT}/",
            "share_base": f"{pub}/share?url=" if via_proxy else f"https://{host}:{PORT}/share?url="}


@app.get("/api/services", dependencies=[Depends(config.require_key)])
def list_services():
    return services.public()


@app.websocket("/api/login/ws")
async def login_ws(ws: WebSocket):
    """Login-Fenster (siehe remote_login.py). Schluessel per Cookie wie bei allen anderen Anfragen."""
    import secrets as _s

    from . import remote_login

    key = ws.cookies.get("key") or ws.query_params.get("key") or ""
    if not _s.compare_digest(key, config.ACCESS_KEY):
        await ws.close(code=4401)
        return
    dev = config.device_id(ws)
    if not dev:
        await ws.close(code=4401)
        return
    await remote_login.session(ws, dev)


@app.get("/api/login/status", dependencies=[Depends(config.require_key)])
def login_status():
    from . import remote_login

    return {"ready": remote_login.ready(), "installing": remote_login.STATE["installing"],
            "error": remote_login.STATE["install_error"]}


@app.post("/api/preview", dependencies=[Depends(config.require_key)])
def preview(body: DownloadIn):
    from . import preview as pv

    try:
        return pv.preview(body.url, body.cookies)
    except services.NotASinglePost as e:
        raise HTTPException(422, f"{e} Ganze Profile bitte im Bereich „Profil“ laden.")
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.post("/api/download", dependencies=[Depends(config.require_key)])
def download(body: DownloadIn, request: Request):
    try:
        return _public(downloader.start(body.url, body.cookies, body.mode, owner=config.device_id(request)))
    except services.NotASinglePost as e:
        raise HTTPException(422, f"{e} Ganze Profile bitte im Bereich „Profil“ laden.")
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.get("/api/jobs", dependencies=[Depends(config.require_key)])
def jobs(request: Request):
    me = config.device_id(request)
    return [_public(j) for j in sorted(downloader.JOBS.values(), key=lambda j: -j["started"]) if j.get("owner") == me]


def _job(job_id: str, request: Request) -> dict:
    j = downloader.JOBS.get(job_id)
    if not j or j.get("owner") != config.device_id(request):  # fremde Auftraege gibt es fuer dich nicht
        raise HTTPException(404, "Auftrag nicht mehr vorhanden (abgeholt oder abgelaufen)")
    return j


@app.get("/api/jobs/{job_id}", dependencies=[Depends(config.require_key)])
def job(job_id: str, request: Request):
    return _public(_job(job_id, request))


@app.delete("/api/jobs/{job_id}", dependencies=[Depends(config.require_key)])
def job_delete(job_id: str, request: Request):
    _job(job_id, request)
    downloader.remove(job_id)
    return {"ok": True}


@app.get("/api/jobs/{job_id}/file/{n}", dependencies=[Depends(config.require_key)])
def job_file(job_id: str, n: int, request: Request, download: bool = False):
    j = _job(job_id, request)
    if not 0 <= n < len(j["files"]):
        raise HTTPException(404, "Datei nicht gefunden")
    f = j["files"][n]
    if not f["path"].is_file():
        raise HTTPException(404, "Datei nicht mehr vorhanden")
    if download:
        downloader.mark_fetched(j, n)
    return FileResponse(f["path"], filename=f["name"] if download else None, headers={"Cache-Control": "no-store"})


# ---------------- Einrichtungsseite (HTTP) ----------------
helper = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@helper.get("/", response_class=HTMLResponse)
def helper_index():
    return FileResponse(STATIC / "setup.html", headers={"Cache-Control": "no-cache"})


helper.get("/faq")(_faq_page)
helper.get("/faq.md")(_faq_md)


@helper.get("/ca.crt")
def helper_ca():
    return ca_crt()


@helper.get("/static/{name}")
def helper_static(name: str):
    if name not in ("style.css", "icon.svg", "icon-192.png", "md.js"):
        raise HTTPException(404)
    return FileResponse(STATIC / name)


@helper.get("/info")
def helper_info():
    from . import certs

    created, until = certs.ca_dates()
    return {"https_port": PORT, "fingerprint": certs.ca_fingerprint(), "version": updates.CURRENT,
            "ca_created": created, "ca_until": until,
            "public_url": (config.SETTINGS.get("public_url") or "") if str(config.SETTINGS.get("public_url") or "").startswith("https://") else ""}


@helper.api_route("/{rest:path}", methods=["GET", "POST"])
def helper_other(rest: str):
    return RedirectResponse("/", status_code=303)


async def helper_dispatch(scope, receive, send):
    """Port der Einrichtungsseite. Kommt die Anfrage ueber die oeffentliche Adresse (Reverse-Proxy, z. B. Pangolin
    mit Ziel http://<host>:8764), wird direkt die App ausgeliefert, sonst die Einrichtungsseite."""
    pub = config.SETTINGS.get("public_url") or ""
    if pub and scope.get("type") in ("http", "websocket"):
        hdr = dict(scope.get("headers") or [])
        host = (hdr.get(b"x-forwarded-host") or hdr.get(b"host") or b"").decode("latin-1").split(",")[0].strip()
        if host.rsplit(":", 1)[0].lower() == (urlparse(pub).hostname or "").lower():
            return await app(scope, receive, send)
    return await helper(scope, receive, send)


# ---------------- Start ----------------
VIRTUAL = ("lo", "docker", "surfshark", "nordlynx", "proton", "mullvad", "nekoray", "outline", "br-", "veth", "virbr", "tun", "tap", "wg", "tailscale", "zt", "vboxnet", "vmnet", "lxc", "cni", "flannel", "ppp")


def lan_ips() -> list[str]:
    """Alle IPv4-Adressen dieses Rechners, die echte Netzwerkkarte (WLAN/LAN) zuerst.

    VPN- und Container-Adressen kommen ans Ende (sie bekommen trotzdem ein Zertifikat,
    werden aber nicht im QR-Code angeboten).
    """
    import ipaddress
    import subprocess

    found: list[tuple[int, str]] = []
    try:
        out = subprocess.run(["ip", "-4", "-o", "addr", "show"], capture_output=True, text=True, timeout=5).stdout
        for line in out.splitlines():
            parts = line.split()
            iface, ip = parts[1], parts[3].split("/")[0]
            if ip.startswith("127."):
                continue
            virtual = iface.startswith(VIRTUAL)
            physical = iface.startswith(("wl", "en", "eth"))
            found.append((0 if physical else 2 if virtual else 1, ip))
    except Exception:
        pass
    if not found:  # Fallback ohne "ip"-Befehl
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("10.255.255.255", 1))
                found.append((1, s.getsockname()[0]))
        except OSError:
            pass
    seen, ips = set(), []
    best = min((p for p, _ in found), default=1)
    PRIMARY_IPS.clear()
    for prio, ip in sorted(found):
        if ip not in seen and ipaddress.ip_address(ip).is_private:
            seen.add(ip)
            ips.append(ip)
            if prio == best:
                PRIMARY_IPS.append(ip)  # nur diese erzwingen ein neues Zertifikat (VPN-IPs wechseln staendig)
    return ips


PRIMARY_IPS: list[str] = []


def _qr(data: str) -> None:
    """QR-Code mittig ins Terminal (bzw. Docker-Log) drucken."""
    import io
    import shutil

    try:
        import qrcode

        qr = qrcode.QRCode(border=1)
        qr.add_data(data)
        buf = io.StringIO()
        qr.print_ascii(out=buf, invert=True)
        lines = buf.getvalue().rstrip("\n").split("\n")
        width = min(shutil.get_terminal_size((80, 24)).columns, 100)
        pad = max(2, (width - max(len(x) for x in lines)) // 2)
        for line in lines:
            print(" " * pad + line)
    except Exception:
        pass


def _box(lines: list[str], color: str, width: int, title: str = "") -> None:
    import re

    r = "\033[0m"
    vis = lambda t: len(re.sub(r"\033\[[0-9;]*m", "", t))
    top = f"─ {title} " if title else ""
    print(f"  {color}┌{top}{'─' * (width - len(top))}┐{r}")
    for line in lines:
        print(f"  {color}│{r} {line}{' ' * (width - 1 - vis(line))}{color}│{r}")
    print(f"  {color}└{'─' * width}┘{r}")


def _has_valid_tls(hostname: str, port: int = 443) -> bool:
    """Hat die Adresse schon ein gueltiges, oeffentliches Zertifikat (z. B. von Pangolin, Traefik, Caddy)?
    Hoechstens ca. 5 Sekunden, auch wenn DNS haengt."""
    import ssl
    import threading

    result = [False]

    def probe():
        try:
            ctx = ssl.create_default_context()
            with socket.create_connection((hostname, port), timeout=4) as sock:
                sock.settimeout(4)
                with ctx.wrap_socket(sock, server_hostname=hostname):
                    result[0] = True
        except Exception:
            pass

    print(f"  Prüfe Zertifikat von {hostname} …", flush=True)
    t = threading.Thread(target=probe, daemon=True)
    t.start()
    t.join(5)
    print(f"  {hostname}: " + ("gültiges Zertifikat gefunden" if result[0] else "kein gültiges Zertifikat, Heimnetz-Modus"), flush=True)
    return result[0]


def detect_public_url() -> None:
    """Feste Adresse/URL pruefen: Liegt dort schon gueltiges HTTPS (Reverse-Proxy), wird sie als
    oeffentliche https-Adresse genutzt, ohne Port und ohne eigene CA auf den Geraeten."""
    import ipaddress

    pub = config.SETTINGS.get("public_url") or ""
    addr = config.SETTINGS.get("address") or ""
    if pub:
        u = urlparse(pub)
        if u.scheme == "http" and u.hostname and _has_valid_tls(u.hostname, 443):
            config.SETTINGS["public_url"] = "https://" + pub.split("://", 1)[1]
        return
    if not addr or addr.endswith(".local") or addr == "localhost":
        return
    try:
        ipaddress.ip_address(addr)
        return  # IP: bleibt im Heimnetz-Modus
    except ValueError:
        pass
    host = addr.split(":")[0]
    if _has_valid_tls(host, 443):
        config.SETTINGS["public_url"] = f"https://{host}"
        config.SETTINGS["address"] = ""


def banner(new_ca: bool, ips: list[str], cert_reason: str = "") -> None:
    from . import certs

    key = config.ACCESS_KEY
    b, d, r = "\033[1m", "\033[2m", "\033[0m"
    pink, warn, ok = "\033[38;5;205m", "\033[38;5;214m", "\033[38;5;114m"
    print()
    _box([f"{pink}▼{r} {b}Media-Leecher{r}  {d}v{updates.CURRENT}{r}", f"{d}Links rein, Medien raus.{r}"], pink, 40)
    print()
    lans = [i for i in ips if certs.allowed(i)]
    fixed = (config.SETTINGS.get("address") or "").strip()
    hosts = ([fixed] if fixed else []) + [i for i in lans if i != fixed]
    pub = config.SETTINGS.get("public_url") or ""
    url = lambda h: f"http://{h}:{HELPER_PORT}/#key={key}"
    if pub:
        # Hinter einem Reverse-Proxy: genau diese Adresse, ohne Port, direkt in die App
        print(f"  {b}Am Handy:{r} QR-Code scannen (öffentliche Adresse)\n")
        _qr(f"{pub}/?key={key}")
        print(f"\n    {pink}•{r} {pub}/?key={key}  {d}(im QR-Code){r}")
        if not pub.startswith("https://"):
            print(f"    {warn}Hinweis:{r} Die öffentliche Adresse sollte mit https:// beginnen, sonst klappt die Anmeldung nicht.")
        if hosts and config.SETTINGS["host"] not in ("127.0.0.1", "localhost"):
            print(f"\n  {b}Im Heimnetz:{r}")
            for h in hosts:
                print(f"    {pink}•{r} {url(h)}")
    elif hosts and config.SETTINGS["host"] not in ("127.0.0.1", "localhost"):
        print(f"  {b}Am Handy:{r} QR-Code scannen (gleiches WLAN)\n")
        _qr(url(hosts[0]))
        print(f"\n  {b}Adressen dieses Rechners:{r}")
        for i, h in enumerate(hosts):
            print(f"    {pink}•{r} {url(h)}" + (f"  {d}(im QR-Code){r}" if i == 0 else ""))
    elif ips:
        print(f"  {warn}Hinweis:{r} Netzwerkadresse {ips[0]} liegt nicht im Heimnetz-Bereich, Handy-Zugriff nicht eingerichtet.")
    print(f"    {pink}•{r} http://localhost:{HELPER_PORT}/#key={key}  {d}(an diesem Rechner){r}\n")
    if pub.startswith("https://"):
        print(f"  {ok}✓{r} {pub} hat ein gültiges Zertifikat: Über diese Adresse muss auf den Geräten nichts installiert werden.\n")
    _box(["Die Seite führt dich durch die Installation des Zertifikats.",
          f"{b}Bitte nicht überspringen:{r} Ohne Zertifikat zeigt der Browser",
          "Warnungen, und „In Fotos sichern“ sowie „als App installieren“",
          "funktionieren nicht."], warn, 66, "WICHTIG beim ersten Mal pro Gerät" + (" (nur Heimnetz)" if pub else ""))
    if new_ca:
        print(f"\n  {warn}Neue Zertifizierungsstelle erzeugt.{r} Auf Geräten mit einer älteren: altes Profil entfernen, neues installieren.")
    elif cert_reason and "noch keins" not in cert_reason:
        print(f"\n  {ok}✓{r} Zertifikat {cert_reason}. Auf den Geräten ist nichts zu tun.")
    print(f"\n  {ok}●{r} {b}Bereit.{r}\n")


def main():
    import asyncio
    import atexit
    import threading

    import uvicorn

    from . import certs

    host = config.SETTINGS["host"]
    detect_public_url()
    ips = lan_ips()
    fixed = (config.SETTINGS.get("address") or "").strip()
    if fixed and fixed not in ips:
        ips = [fixed, *ips]  # fest eingetragene Adresse kommt immer ins Zertifikat
    new_ca, cert_reason = certs.ensure(ips, ([fixed] if fixed else []) + PRIMARY_IPS)
    config.cleanup_stale(0)  # Reste eines abgebrochenen Laufs entfernen
    atexit.register(downloader.remove_all)
    threading.Thread(target=downloader.reaper, daemon=True).start()
    updates.start_background()
    banner(new_ca, ips, cert_reason)

    async def _warm():
        from . import remote_login

        await remote_login.ensure_browser()  # Login-Browser im Hintergrund bereitstellen (einmalig)

    main_srv = uvicorn.Server(uvicorn.Config(app, host=host, port=PORT, log_level="warning", access_log=False,
                                             ssl_certfile=str(certs.SRV_CRT), ssl_keyfile=str(certs.SRV_KEY)))
    help_srv = uvicorn.Server(uvicorn.Config(helper_dispatch, host=host, port=HELPER_PORT, log_level="warning", access_log=False))

    async def run_both():
        await asyncio.gather(main_srv.serve(), help_srv.serve(), _warm())

    try:
        asyncio.run(run_both())
    except KeyboardInterrupt:
        pass
    finally:
        downloader.remove_all()


if __name__ == "__main__":
    main()
