#!/usr/bin/env bash
# Startet Media-Leecher. Beim ersten Mal wird eine eigene Python-Umgebung eingerichtet.
set -e
cd "$(dirname "$0")"

# Fremde Python-Pfade (z. B. /usr/lib/python3/dist-packages) duerfen die eigene Umgebung nicht stoeren
unset PYTHONPATH PYTHONHOME PIP_REQUIRE_VIRTUALENV PIP_USER
export PYTHONNOUSERSITE=1

PY=.venv/bin/python
REQ_HASH=$(sha256sum requirements.txt | cut -c1-16)

setup_venv() {
  echo "Richte Python-Umgebung ein (einmalig, 1-2 Minuten) ..."
  rm -rf .venv
  if ! /usr/bin/python3 -m venv .venv 2>/dev/null; then
    echo "Python-venv fehlt. Bitte einmal ausfuehren:  sudo apt install python3-venv ffmpeg"
    exit 1
  fi
  # pip in der Umgebung sicherstellen (manche Systeme legen es nicht oder kaputt an)
  "$PY" -m pip --version >/dev/null 2>&1 || "$PY" -m ensurepip --upgrade >/dev/null
  "$PY" -m pip install -q --disable-pip-version-check -r requirements.txt
  echo "$REQ_HASH" > .venv/.fertig
}

# Neu einrichten, wenn die Umgebung fehlt, halb fertig oder kaputt ist
if [ ! -f .venv/.fertig ] || ! "$PY" -c "import fastapi, uvicorn, yt_dlp, gallery_dl" 2>/dev/null; then
  setup_venv
elif [ "$(cat .venv/.fertig)" != "$REQ_HASH" ]; then
  # Neue Version braucht weitere Pakete
  echo "Ergaenze Python-Pakete fuer die neue Version ..."
  "$PY" -m pip install -q --disable-pip-version-check -r requirements.txt
  echo "$REQ_HASH" > .venv/.fertig
fi
# yt-dlp und gallery-dl werden beim Start und dann taeglich im Hintergrund aktualisiert (siehe app/updates.py)

command -v ffmpeg >/dev/null || echo "Hinweis: ffmpeg fehlt. Fuer manche Videos und „Nur Ton“ noetig: sudo apt install ffmpeg"
exec "$PY" -m app.server
