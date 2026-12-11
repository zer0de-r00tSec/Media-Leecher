"""Update-Check im Hintergrund: beim Start und dann alle 24 Stunden, solange die App laeuft.

- yt-dlp und gallery-dl werden automatisch aktualisiert (die muessen oft nachziehen).
- Fuer die App selbst gibt es nur einen Hinweis mit Anleitung, nichts wird ungefragt installiert.
Nichts davon wird auf die Platte geschrieben (ausser den aktualisierten Paketen in .venv).
"""
import os
import subprocess
import sys
import threading
import time
import urllib.request
from importlib import metadata

from . import config
from .config import BASE

REPO = "zer0de-r00tSec/Media-Leecher"
REPO_URL = f"https://github.com/{REPO}"
VERSION_URL = f"https://raw.githubusercontent.com/{REPO}/main/VERSION"
CURRENT = (BASE / "VERSION").read_text().strip() if (BASE / "VERSION").exists() else "0.0.0"
INTERVAL = 24 * 3600

STATE = {"current": CURRENT, "latest": None, "update_available": False, "checked": None,
         "tools": {}, "error": None, "how": ""}


def _v(s: str) -> tuple:
    return tuple(int(x) for x in s.strip().lstrip("v").split(".")[:3] if x.isdigit())


def _tool_versions() -> dict:
    out = {}
    for p in ("yt-dlp", "gallery-dl"):
        try:
            out[p] = metadata.version(p)
        except metadata.PackageNotFoundError:
            out[p] = None
    return out


def _how() -> str:
    dist = os.environ.get("MEDIA_LEECHER_DIST", "").lower()
    if dist == "docker":
        return ("Neues Image ziehen: „docker pull ghcr.io/zer0de-r00tsec/media-leecher:latest“, dann den Container "
                "neu erstellen. Deine Einstellungen bleiben im Volume erhalten.")
    if dist == "appimage":
        return "Neue Media-Leecher-…AppImage von GitHub Releases laden und die alte ersetzen. Einstellungen bleiben erhalten."
    if dist == "windows":
        return "Neues Setup von GitHub Releases laden und installieren. Einstellungen bleiben erhalten."
    if (BASE / ".git").exists():
        return f"Media-Leecher beenden (Strg+C), dann im Ordner {BASE} „git pull“ ausführen und neu starten."
    return ("Media-Leecher beenden (Strg+C). Im Ordner, aus dem du installiert hast: „git pull“ und dann "
            "„./install.sh“ ausführen. Ohne Git: auf GitHub „Code → Download ZIP“, entpacken, „./install.sh“ ausführen. "
            "Deine Einstellungen bleiben erhalten.")


def check_once() -> None:
    before = _tool_versions()
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check",
                        "--upgrade", "yt-dlp", "gallery-dl"], capture_output=True, timeout=300)
    except Exception:
        pass
    # importlib.metadata cached nicht, liest frisch
    after = _tool_versions()
    STATE["tools"] = {k: {"version": after[k], "updated": before[k] != after[k]} for k in after}
    try:
        req = urllib.request.Request(VERSION_URL, headers={"User-Agent": f"Media-Leecher/{CURRENT}"})
        with urllib.request.urlopen(req, timeout=15) as r:
            latest = r.read(64).decode().strip()
        STATE["latest"] = latest
        STATE["update_available"] = bool(_v(latest)) and _v(latest) > _v(CURRENT)
        STATE["error"] = None
    except Exception as e:
        STATE["error"] = f"Update-Check fehlgeschlagen: {e.__class__.__name__}"
    STATE["checked"] = time.time()
    STATE["how"] = _how()
    if STATE["update_available"]:
        print(f"\n  >>> Neue Version v{STATE['latest']} verfügbar (du hast v{CURRENT}).\n      {STATE['how']}\n")
    for k, t in STATE["tools"].items():
        if t["updated"] and config.SETTINGS.get("debug"):
            print(f"  {k} wurde auf {t['version']} aktualisiert.")


def loop() -> None:
    time.sleep(5)
    while True:
        check_once()
        time.sleep(INTERVAL)


def start_background() -> None:
    threading.Thread(target=loop, daemon=True, name="update-check").start()
