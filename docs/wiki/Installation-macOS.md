# 🍎 Installation unter macOS

Dauer: etwa 10 Minuten. Für Mac gibt es (noch) kein fertiges Programm, wir richten es über **Homebrew** ein.
Alternative: [[Docker|Installation-Docker]] mit Docker Desktop.

## 1. Terminal öffnen
**Cmd + Leertaste** → „Terminal“ tippen → Enter.

## 2. Homebrew installieren (falls noch nicht da)
Prüfen: `brew --version`. Kommt „command not found“, dann:
```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```
Dem Text folgen (Mac-Passwort eingeben, beim Tippen erscheint nichts, das ist normal).
Am Ende zeigt Homebrew zwei Befehle unter **„Next steps“** an: diese **kopieren und ausführen**.

## 3. Python, ffmpeg und Git
```bash
brew install python@3.12 ffmpeg git
```

## 4. Media-Leecher herunterladen und einrichten
```bash
cd ~
git clone https://github.com/zer0de-r00tSec/Media-Leecher.git
cd Media-Leecher
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## 5. Starten
```bash
cd ~/Media-Leecher
.venv/bin/python -m app.server
```
macOS fragt: **„Soll Python eingehende Netzwerkverbindungen akzeptieren?“** → **Erlauben**.

Der **QR-Code** erscheint im Terminal → [[Erster Start|Erster-Start]].

## Später starten
Terminal öffnen und:
```bash
cd ~/Media-Leecher && .venv/bin/python -m app.server
```
Beenden mit **Ctrl + C**.

## Aktualisieren
```bash
cd ~/Media-Leecher
git pull
.venv/bin/pip install -r requirements.txt
```

## Entfernen
Ordner `~/Media-Leecher` und `~/.config/media-leecher` löschen.
