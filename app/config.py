"""Gemeinsame Einstellungen. Werden aus settings.json (neben start.sh) gelesen.

Grundsatz: Der PC ist nur Durchreiche. Logins, Protokolle und Mediendateien bleiben beim Client
(Browser am Handy oder PC). Auf dem PC wird nur in einem temporaeren Arbeitsordner gearbeitet
(standardmaessig im RAM unter /dev/shm), der danach wieder geloescht wird.
"""
import json
import os
import secrets
import shutil
import tempfile
import time
from pathlib import Path

from fastapi import HTTPException, Request

BASE = Path(__file__).resolve().parent.parent
SETTINGS_FILE = BASE / "settings.json"
WORK_PREFIX = "media-leecher-"

DEFAULTS = {
    "host": "0.0.0.0",
    "port": 8765,
    # Zugriffsschluessel fuer Geraete im WLAN. Leer = wird beim ersten Start erzeugt.
    "access_key": "",
    # Wo temporaer gearbeitet wird. Leer = /dev/shm (RAM), sonst Systemtemp.
    "temp_dir": "",
    # Spaetestens nach so vielen Minuten werden nicht abgeholte Dateien geloescht.
    "temp_ttl_minutes": 30,
    # Optional: Pfad zu einem Chromium/Chrome fuer das Login-Fenster. Leer = eigener Chromium im App-Ordner.
    "login_browser": "",
    # Optional: feste Adresse fuer QR-Code und Zertifikat (z. B. 192.168.0.7 oder hellb0x.local).
    # Leer = automatisch alle Adressen dieses Rechners. Spaeter auch fuer Docker/certbot.
    "address": "",
    # Optional: oeffentliche HTTPS-Adresse hinter einem Reverse-Proxy/Tunnel (z. B. https://leech.example.org).
    # Gesetzt = QR-Code zeigt diese Adresse ohne Port. Der Proxy leitet auf https://<host>:<port> weiter.
    "public_url": "",
    # iCloud-Link zum fertigen iOS-Kurzbefehl "Media-Leecher" (fragt beim Hinzufuegen die Adresse ab).
    # Gesetzt = in der App ein Knopf "Kurzbefehl hinzufuegen" statt der Bauanleitung.
    "ios_shortcut": "https://www.icloud.com/shortcuts/b322c9ecc1b24b6fae10012b34f3c72e",
}
# Alte Schluessel aus frueheren Versionen, die nicht mehr verwendet werden
# Der Rechner, auf dem der Server laeuft, wird nie ausgelesen: Logins kommen nur vom Client.
_OBSOLETE = ("download_dir", "cookies_from_browser", "cookies_file", "pc_browser_cookies", "pc_login_import", "debug")


def load() -> dict:
    data = dict(DEFAULTS)
    stored = json.loads(SETTINGS_FILE.read_text(encoding="utf-8")) if SETTINGS_FILE.exists() else {}
    data.update({k: v for k, v in stored.items() if k not in _OBSOLETE})
    if not data.get("access_key"):
        data["access_key"] = secrets.token_urlsafe(12)
    if data != stored:
        SETTINGS_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.chmod(SETTINGS_FILE, 0o600)
    return data


SETTINGS = load()


def _normalize_addresses() -> None:
    """Eine URL im Feld address (mit http:// oder https://) ist eine oeffentliche URL hinter einem Proxy."""
    addr = str(SETTINGS.get("address") or "").strip()
    pub = str(SETTINGS.get("public_url") or "").strip()
    if "://" in addr:
        pub = pub or addr
        addr = ""
    elif addr:
        addr = addr.split("/")[0]  # "name.tld/" oder "name.tld/pfad" -> nur der Name
    if pub and "://" not in pub:
        pub = "https://" + pub
    SETTINGS["address"] = addr
    SETTINGS["public_url"] = pub.rstrip("/")


_normalize_addresses()
# Nur fuer Entwickler, nicht dokumentiert: MEDIA_LEECHER_DEBUG=1 zeigt Protokolle, Links und Dateinamen.
SETTINGS["debug"] = os.environ.get("MEDIA_LEECHER_DEBUG", "") in ("1", "true", "yes")
ACCESS_KEY: str = SETTINGS["access_key"]
TTL = int(SETTINGS["temp_ttl_minutes"]) * 60


def temp_root() -> Path:
    if SETTINGS.get("temp_dir"):
        return Path(SETTINGS["temp_dir"]).expanduser()
    shm = Path("/dev/shm")
    return shm if shm.is_dir() and os.access(shm, os.W_OK) else Path(tempfile.gettempdir())


def make_workdir() -> Path:
    """Neuer, nur fuer diesen Benutzer lesbarer Arbeitsordner (im RAM, wenn moeglich)."""
    return Path(tempfile.mkdtemp(prefix=WORK_PREFIX, dir=temp_root()))


def remove_workdir(path: Path | str | None) -> None:
    if path and Path(path).name.startswith(WORK_PREFIX):
        shutil.rmtree(path, ignore_errors=True)


def cleanup_stale(max_age: float = 0) -> None:
    """Loescht liegengebliebene Arbeitsordner (beim Start alle, sonst nur abgelaufene)."""
    now = time.time()
    for root in {temp_root(), Path(tempfile.gettempdir())}:
        for d in root.glob(WORK_PREFIX + "*"):
            try:
                if d.is_dir() and (not hasattr(os, "getuid") or d.stat().st_uid == os.getuid()) and now - d.stat().st_mtime >= max_age:
                    shutil.rmtree(d, ignore_errors=True)
            except OSError:
                pass


# ---------- Logins ----------
def _write_client_cookies(cookies_text: str | None, workdir: Path) -> str | None:
    """Cookies vom Client (Netscape-Format) nur in den Arbeitsordner schreiben."""
    if not cookies_text or not cookies_text.strip():
        return None
    f = workdir / "cookies.txt"
    body = cookies_text if cookies_text.lstrip().startswith("# Netscape") else "# Netscape HTTP Cookie File\n" + cookies_text
    f.write_text(body.rstrip("\n") + "\n", encoding="utf-8")
    os.chmod(f, 0o600)
    return str(f)


def _cookie_args(url, cookies_text, workdir) -> list[str]:
    if workdir and (f := _write_client_cookies(cookies_text, Path(workdir))):
        return ["--cookies", f]
    return []


def cookie_args_ytdlp(url: str | None = None, cookies_text: str | None = None, workdir: Path | None = None) -> list[str]:
    return _cookie_args(url, cookies_text, workdir)


def cookie_args_gallerydl(url: str | None = None, cookies_text: str | None = None, workdir: Path | None = None) -> list[str]:
    return _cookie_args(url, cookies_text, workdir)


# ---------- Nichts auf der Platte hinterlassen ----------
def isolation_gallerydl(workdir: Path) -> list[str]:
    """Keine Konfig von der Platte lesen, Cache (Logins, Sitzungen) nur im Arbeitsordner."""
    return ["--config-ignore", "--cache-file", str(Path(workdir) / "gdl-cache.sqlite3")]


def isolation_ytdlp() -> list[str]:
    return ["--ignore-config", "--no-cache-dir"]


def device_id(conn) -> str:
    """Zufaellige Geraete-ID dieses Browsers (HttpOnly-Cookie 'dev', von der Middleware vergeben).

    Der Zugriffsschluessel ist fuer alle gleich. Auftraege, Dateien und Login-Fenster gehoeren
    aber immer nur dem Geraet, das sie gestartet hat. Funktioniert fuer Request und WebSocket."""
    dev = getattr(getattr(conn, "state", None), "dev", None) or conn.cookies.get("dev") or ""
    return dev if len(dev) >= 16 else ""


def require_key(request: Request) -> None:
    """FastAPI-Dependency: Schluessel per Header X-Key, Cookie 'key' oder ?key=."""
    key = (
        request.headers.get("x-key")
        or request.cookies.get("key")
        or request.query_params.get("key")
    )
    if not key or not secrets.compare_digest(key, ACCESS_KEY):
        raise HTTPException(status_code=401, detail="Zugriffsschluessel fehlt oder ist falsch")

