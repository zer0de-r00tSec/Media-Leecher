#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────
#  Media-Leecher – Installer für Linux
#  (getestet für Linux Mint / Ubuntu / Debian)
#
#  ./install.sh              installieren oder aktualisieren
#  ./install.sh --uninstall  wieder entfernen
# ─────────────────────────────────────────────────────────────
set -euo pipefail

APP_NAME="Media-Leecher"
APP_ID="media-leecher"
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="${XDG_DATA_HOME:-$HOME/.local/share}/$APP_ID"
BIN_DIR="$HOME/.local/bin"
LAUNCHER="$BIN_DIR/$APP_ID"
DESKTOP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
DESKTOP_FILE="$DESKTOP_DIR/$APP_ID.desktop"
PORT=8765        # App (HTTPS)
SETUP_PORT=8764  # Einrichtungsseite fürs Zertifikat (HTTP)
VERSION="$(cat "$SRC/VERSION" 2>/dev/null || echo "?")"

# Fremde Python-Pfade (z. B. global gesetztes PYTHONPATH) dürfen die eigene Umgebung nicht stören
unset PYTHONPATH PYTHONHOME PIP_REQUIRE_VIRTUALENV PIP_USER
export PYTHONNOUSERSITE=1

# ---------- Aussehen ----------
if [ -t 1 ]; then
  B=$'\e[1m'; D=$'\e[2m'; R=$'\e[0m'; G=$'\e[32m'; Y=$'\e[33m'; RED=$'\e[31m'; C=$'\e[36m'; M=$'\e[35m'
else
  B= D= R= G= Y= RED= C= M=
fi
STEP=0; STEPS=8
banner() {
  echo
  echo "${M}${B}   ╭────────────────────────────────────╮${R}"
  echo "${M}${B}   │    📥  ${APP_NAME} · Installer   │${R}"
  echo "${D}   Version ${VERSION}${R}"
  echo "${M}${B}   ╰────────────────────────────────────╯${R}"
  echo "${D}   Medien von Instagram, Facebook, X & Co. aufs Handy${R}"
  echo
}
step() { STEP=$((STEP + 1)); echo; echo "${C}${B}[$STEP/$STEPS]${R} ${B}$*${R}"; }
ok()   { echo "   ${G}✔${R} $*"; }
warn() { echo "   ${Y}!${R} $*"; }
fail() { echo; echo "   ${RED}✘ $*${R}"; exit 1; }
ask()  { # ask "Frage" -> 0 bei ja
  local a; read -r -p "   ${Y}?${R} $1 [J/n] " a </dev/tty || a=n
  [[ -z "$a" || "$a" =~ ^[JjYy] ]]
}
spin() { # spin "Text" befehl...
  local msg="$1"; shift
  local log; log="$(mktemp)"
  "$@" >"$log" 2>&1 &
  local pid=$! i=0 f=(⠋ ⠙ ⠹ ⠸ ⠼ ⠴ ⠦ ⠧ ⠇ ⠏)
  while kill -0 "$pid" 2>/dev/null; do
    [ -t 1 ] && printf "\r   ${C}%s${R} %s" "${f[i++ % 10]}" "$msg"
    sleep 0.1
  done
  if wait "$pid"; then
    [ -t 1 ] && printf "\r\e[K"; ok "$msg"; rm -f "$log"
  else
    [ -t 1 ] && printf "\r\e[K"; echo "   ${RED}✘${R} $msg"; tail -n 20 "$log"; rm -f "$log"; return 1
  fi
}

# ---------- Deinstallation ----------
if [ "${1:-}" = "--uninstall" ]; then
  banner
  echo "   Entfernt: $DEST, $LAUNCHER, $DESKTOP_FILE"
  ask "Wirklich deinstallieren?" || { echo "   Abgebrochen."; exit 0; }
  rm -rf "$DEST" "$LAUNCHER" "$DESKTOP_FILE"
  CONF="${XDG_CONFIG_HOME:-$HOME/.config}/$APP_ID"
  if [ -d "$CONF" ]; then
    echo "   Das Zertifikat (CA) liegt in ${CONF/#$HOME/\~}. Behältst du es, müssen deine Geräte bei einer"
    echo "   Neuinstallation nichts neu einrichten."
    if ask "Zertifikat trotzdem löschen?"; then rm -rf "$CONF"; ok "Zertifikat gelöscht (auf den Geräten bitte auch entfernen, siehe FAQ)"; fi
  fi
  command -v update-desktop-database >/dev/null && update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true
  ok "Deinstalliert. Eine ufw-Regel für die Ports bleibt bestehen (entfernen: sudo ufw delete allow $SETUP_PORT:$PORT/tcp)."
  exit 0
fi

banner
[ "$(id -u)" -eq 0 ] && [ -z "${ML_ALLOW_ROOT:-}" ] && fail "Bitte NICHT mit sudo starten. Der Installer fragt selbst, wenn er sudo braucht."
[ -f "$SRC/app/server.py" ] || fail "app/server.py nicht gefunden. Bitte install.sh aus dem entpackten Ordner starten."

# ---------- 1. Systempakete ----------
step "Systempakete prüfen"
missing=()
[ -x /usr/bin/python3 ] || missing+=(python3)
/usr/bin/python3 -c "import ensurepip, venv" 2>/dev/null || missing+=(python3-venv)
command -v ffmpeg >/dev/null || missing+=(ffmpeg)
if [ ${#missing[@]} -eq 0 ]; then
  ok "python3, python3-venv und ffmpeg sind da"
else
  warn "Fehlt: ${missing[*]}"
  if command -v apt-get >/dev/null && ask "Jetzt mit 'sudo apt install ${missing[*]}' nachinstallieren?"; then
    sudo apt-get update -qq && sudo apt-get install -y "${missing[@]}"
    ok "Pakete installiert"
  else
    [[ " ${missing[*]} " == *" python3"* ]] && fail "Ohne python3/python3-venv geht es nicht. Bitte nachinstallieren und erneut starten."
    warn "Ohne ffmpeg gehen manche Videos nicht (sudo apt install ffmpeg)."
  fi
fi
pyver="$(/usr/bin/python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
/usr/bin/python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || fail "Python $pyver ist zu alt, mindestens 3.10 nötig."
ok "Python $pyver"

# ---------- 2. Dateien kopieren ----------
step "App nach ${DEST/#$HOME/\~} kopieren"
mkdir -p "$DEST"
# Eigene Einstellungen, Login-Browser (.browsers/) und Python-Umgebung bleiben bei einem Update erhalten.
# Das Zertifikat liegt ohnehin außerhalb in ~/.config/media-leecher/certs und wird nie angefasst.
tar -C "$SRC" \
  --exclude=.git --exclude=.venv --exclude=__pycache__ --exclude=settings.json \
  --exclude=konten --exclude=certs --exclude=.browsers --exclude='*.zip' \
  -cf - . | tar -C "$DEST" -xf -
chmod +x "$DEST/start.sh" "$DEST/install.sh" 2>/dev/null || true
ok "Dateien kopiert"

# ---------- 3. Python-Umgebung ----------
step "Eigene Python-Umgebung einrichten"
PY="$DEST/.venv/bin/python"
if [ ! -x "$PY" ] || ! "$PY" -c "import sys" 2>/dev/null; then
  rm -rf "$DEST/.venv"
  spin "Umgebung anlegen" /usr/bin/python3 -m venv "$DEST/.venv" || exit 1
fi
"$PY" -m pip --version >/dev/null 2>&1 || spin "pip einrichten" "$PY" -m ensurepip --upgrade || exit 1
spin "Abhängigkeiten laden (FastAPI, yt-dlp, gallery-dl …)" \
  "$PY" -m pip install -q --upgrade -r "$DEST/requirements.txt" || exit 1
"$PY" -c "import fastapi, uvicorn, yt_dlp, gallery_dl" || fail "Python-Pakete konnten nicht geladen werden."
sha256sum "$DEST/requirements.txt" | cut -c1-16 >"$DEST/.venv/.fertig"   # gleiche Prüfsumme wie start.sh
ok "yt-dlp $("$PY" -m yt_dlp --version 2>/dev/null) · gallery-dl $("$PY" -m gallery_dl --version 2>/dev/null)"

# ---------- 4. Login-Browser ----------
step "Login-Browser (Chromium, einmalig ca. 150 MB)"
export PLAYWRIGHT_BROWSERS_PATH="$DEST/.browsers"
if "$PY" -c "import playwright" 2>/dev/null; then
  if ! spin "Chromium für das Login-Fenster laden" timeout 900 "$PY" -m playwright install chromium; then
    warn "Download fehlgeschlagen, die App versucht es beim ersten Login erneut."
  # Fehlende Systembibliotheken? Auf Linux Mint mit Desktop meist schon vorhanden.
  elif ! "$PY" - <<'PYEOF' >/dev/null 2>&1
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    p.chromium.launch(headless=True).close()
PYEOF
  then
    warn "Chromium startet noch nicht, es fehlen Systembibliotheken."
    if ask "Mit sudo nachinstallieren (playwright install-deps chromium)?"; then
      sudo env PLAYWRIGHT_BROWSERS_PATH="$PLAYWRIGHT_BROWSERS_PATH" "$PY" -m playwright install-deps chromium && ok "Systembibliotheken installiert"
    else
      warn "Übersprungen. Login per Fenster geht dann evtl. nicht, cookies.txt geht immer."
    fi
  else
    ok "Login-Browser startklar"
  fi
else
  ok "Nicht nötig für diese Version"
fi

# ---------- 5. Adresse ----------
step "Adresse für QR-Code und Zertifikat (optional)"
SETTINGS="$DEST/settings.json"
cur="$("$PY" -c 'import json,sys; print(json.load(open(sys.argv[1])).get("address",""))' "$SETTINGS" 2>/dev/null || true)"
echo "   ${D}Leer = automatisch (alle Netzwerkadressen dieses Rechners). Fest z. B. 192.168.0.7 oder meinpc.local${R}"
addr="$cur"
if [ -t 0 ] || [ -r /dev/tty ]; then
  read -r -p "   ${Y}?${R} Feste Adresse [${cur:-automatisch}]: " addr </dev/tty 2>/dev/null || addr="$cur"
  addr="${addr:-$cur}"
fi
if [[ -n "$addr" && ! "$addr" =~ ^[A-Za-z0-9.:-]+$ ]]; then
  warn "„$addr“ ist keine gültige IP oder Rechnername, bleibe bei automatisch."; addr=""
fi
"$PY" - "$SETTINGS" "$addr" <<'PYEOF'
import json, os, sys
p, addr = sys.argv[1], sys.argv[2]
d = json.load(open(p)) if os.path.exists(p) else {}
d["address"] = addr
open(p, "w").write(json.dumps(d, indent=2, ensure_ascii=False))
os.chmod(p, 0o600)
PYEOF
ok "Adresse: ${addr:-automatisch} ${D}(ändern: install.sh erneut oder settings.json)${R}"

# ---------- 6. Startbefehl ----------
step "Startbefehl '$APP_ID' anlegen"
mkdir -p "$BIN_DIR"
cat >"$LAUNCHER" <<EOF
#!/usr/bin/env bash
exec "$DEST/start.sh" "\$@"
EOF
chmod +x "$LAUNCHER"
ok "${LAUNCHER/#$HOME/\~}"
case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) warn "~/.local/bin ist noch nicht im PATH. Nach dem nächsten Anmelden geht es, oder: export PATH=\"\$HOME/.local/bin:\$PATH\"";;
esac

# ---------- 7. Menüeintrag ----------
step "Eintrag im Startmenü anlegen"
mkdir -p "$DESKTOP_DIR"
ICON="$DEST/app/static/icon-512.png"
[ -f "$ICON" ] || ICON="applications-multimedia"
cat >"$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=$APP_NAME
GenericName=Medien-Downloader
Comment=Links von Instagram, Facebook, X & Co. einfügen und Medien aufs Handy laden
Exec=$DEST/start.sh
Path=$DEST
Icon=$ICON
Terminal=true
Categories=Network;AudioVideo;Utility;
Keywords=instagram;facebook;twitter;x;download;video;bild;
StartupNotify=false
EOF
command -v update-desktop-database >/dev/null && update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true
ok "„$APP_NAME“ im Menü (startet in einem Terminal, Strg+C beendet)"

# ---------- 8. Firewall ----------
step "Firewall für das Handy (Ports $SETUP_PORT und $PORT)"
if [ -x /usr/sbin/ufw ] || command -v ufw >/dev/null; then
  status="$(sudo -n ufw status 2>/dev/null || true)"
  if [ -n "$status" ] && grep -q "^$SETUP_PORT:$PORT/tcp.*ALLOW" <<<"$status"; then
    ok "Ports $SETUP_PORT-$PORT sind in ufw schon freigegeben"
  elif ask "Ports $SETUP_PORT-$PORT in ufw freigeben, damit das Handy im WLAN zugreifen kann? (braucht sudo)"; then
    if sudo ufw allow "$SETUP_PORT:$PORT/tcp" >/dev/null; then ok "ufw: $SETUP_PORT:$PORT/tcp erlaubt"; else warn "ufw-Regel konnte nicht gesetzt werden"; fi
  else
    warn "Übersprungen. Später: sudo ufw allow $SETUP_PORT:$PORT/tcp"
  fi
else
  ok "ufw nicht installiert, nichts zu tun"
fi

# ---------- Fertig ----------
echo
echo "${G}${B}   ✨ Fertig! ${APP_NAME} v${VERSION} ist installiert.${R}"
echo
echo "   Starten:   ${B}$APP_ID${R}   ${D}(oder im Startmenü „$APP_NAME“)${R}"
echo "   Entfernen: ${D}$DEST/install.sh --uninstall${R}"
echo
echo "${C}${B}   ┌─ 👀 Schau ins Terminal ──────────────────────────────────────────┐${R}"
echo "${C}   │${R} Beim Start zeigt Media-Leecher hier im Terminal alles Wichtige:"
echo "${C}   │${R} ${B}QR-Code fürs Handy${R}, alle Adressen dieses Rechners, Hinweise zum"
echo "${C}   │${R} Zertifikat und Fehlermeldungen. Klappt etwas nicht, steht es dort."
echo "${C}${B}   └───────────────────────────────────────────────────────────────────┘${R}"
echo
echo "   ${Y}Bitte nur eigene oder frei verfügbare Inhalte laden.${R}"
echo
if ask "Jetzt starten und QR-Code zeigen?"; then
  echo; echo "   ${D}Media-Leecher startet …${R}"
  exec "$DEST/start.sh"
fi
echo "   Später starten mit ${B}$APP_ID${R}, dann erscheint der QR-Code."

