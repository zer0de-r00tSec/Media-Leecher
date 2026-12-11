# 🐧 Installation unter Linux (Mint, Ubuntu, Debian)

Dauer: etwa 5 Minuten. Du brauchst: Internet und dein normales Benutzerkonto (mit sudo-Passwort).

## 1. Terminal öffnen

- **Linux Mint:** Startmenü → „Terminal“ eintippen → Enter. Oder **Strg + Alt + T**.
- **Ubuntu:** **Strg + Alt + T**.

Ein schwarzes oder dunkles Fenster geht auf. Dort tippst (oder kopierst) du die Befehle unten rein und drückst jeweils **Enter**.

> 💡 Einfügen im Terminal geht mit **Strg + Umschalt + V** (nicht nur Strg + V).

## 2. Git installieren (falls noch nicht da)

```bash
sudo apt update && sudo apt install -y git
```

Du wirst nach deinem Passwort gefragt. Beim Tippen siehst du **keine Sternchen**, das ist normal. Einfach tippen und Enter.

## 3. Media-Leecher herunterladen

```bash
cd ~
git clone https://github.com/zer0de-r00tSec/Media-Leecher.git
cd Media-Leecher
```

> Ohne Git geht es auch: Auf der [GitHub-Seite](https://github.com/zer0de-r00tSec/Media-Leecher) auf den grünen Knopf
> **Code → Download ZIP**, die ZIP in deinen Persönlichen Ordner entpacken, dann im Terminal `cd ~/Media-Leecher-main`.

## 4. Installer starten

```bash
./install.sh
```

**Nicht** `sudo ./install.sh`! Der Installer fragt selbst, wenn er Rechte braucht.

Der Installer arbeitet 8 Schritte ab. Bei Fragen mit **[J/n]** reicht **Enter** für „Ja“:

| Schritt | Was passiert | Was du tust |
|---|---|---|
| 1 Systempakete | prüft python3, python3-venv, ffmpeg | bei „Jetzt nachinstallieren?“ **Enter**, Passwort eingeben |
| 2 Kopieren | App nach `~/.local/share/media-leecher` | nichts |
| 3 Python-Umgebung | lädt Pakete (1–2 Min.) | warten |
| 4 Login-Browser | lädt Chromium (ca. 150 MB) | warten. Fragt er nach Systembibliotheken: **Enter** |
| 5 Adresse | feste IP/Name für den QR-Code | einfach **Enter** (= automatisch) |
| 6 Startbefehl | legt `media-leecher` an | nichts |
| 7 Startmenü | Eintrag „Media-Leecher“ | nichts |
| 8 Firewall | Ports 8764 und 8765 freigeben | **Enter**, damit das Handy zugreifen kann |

Am Ende: **„Jetzt starten und QR-Code zeigen?“** → **Enter**.

## 5. Fertig!

Im Terminal erscheint ein **QR-Code**. Weiter geht es mit [[Erster Start|Erster-Start]].

## Später starten
- Startmenü → **Media-Leecher**, oder
- im Terminal: `media-leecher`

Die App läuft, solange das Fenster offen ist. Beenden mit **Strg + C** oder Fenster schließen.

## Aktualisieren
Die App zeigt oben einen Hinweis, wenn es eine neue Version gibt. Dann:
```bash
cd ~/Media-Leecher
git pull
./install.sh
```
Einstellungen und Zertifikat bleiben erhalten.

## Deinstallieren
```bash
~/.local/share/media-leecher/install.sh --uninstall
```

## Probleme?
| Meldung | Lösung |
|---|---|
| `Permission denied` bei `./install.sh` | `chmod +x install.sh` und nochmal |
| `media-leecher: Befehl nicht gefunden` | einmal ab- und wieder anmelden, oder Startmenü nutzen |
| Handy erreicht die Seite nicht | gleiches WLAN? `sudo ufw allow 8764:8765/tcp` |
| Python zu alt | mindestens Python 3.10 nötig (Mint 21+, Ubuntu 22.04+, Debian 12+) |
