# 📦 Linux AppImage (ohne Installation)

Eine einzige Datei, die auf fast jedem Linux läuft (Fedora, Arch, openSUSE, Mint, Ubuntu …). Nichts wird installiert.

## 1. Herunterladen
Auf [Releases](https://github.com/zer0de-r00tSec/Media-Leecher/releases/latest) die Datei
**`Media-Leecher-…-x86_64.AppImage`** anklicken. Sie landet in **Downloads**.

## 2. Ausführbar machen
**Mit der Maus:** Rechtsklick auf die Datei → **Eigenschaften** → Reiter **Rechte** →
Haken bei **„Datei als Programm ausführen“** → Schließen.

**Oder im Terminal:**
```bash
chmod +x ~/Downloads/Media-Leecher-*-x86_64.AppImage
```

## 3. Starten
Doppelklick auf die Datei. Es öffnet sich ein Terminal-Fenster mit dem QR-Code → [[Erster Start|Erster-Start]].

## Wichtig
- **Ubuntu 22.04 und neuer** brauchen einmal FUSE:
  ```bash
  sudo apt install libfuse2      # Ubuntu 22.04 / Mint 21
  sudo apt install libfuse2t64   # Ubuntu 24.04 / Mint 22
  ```
- **ffmpeg** für „Nur Ton“ und manche Videos: `sudo apt install ffmpeg` (Fedora: `sudo dnf install ffmpeg`).
- **Firewall:** `sudo ufw allow 8764:8765/tcp` (Fedora: `sudo firewall-cmd --add-port=8764-8765/tcp --permanent && sudo firewall-cmd --reload`).
- Einstellungen liegen in `~/.local/share/media-leecher-appimage`, das Zertifikat in `~/.config/media-leecher/certs`.
- **Updates:** neue AppImage laden und die alte löschen. yt-dlp und gallery-dl sind in der AppImage enthalten. Wenn eine Plattform nicht mehr geht,
  hilft die neueste AppImage oder die [[Linux-Installation|Installation-Linux]], die sich selbst aktualisiert.

## Entfernen
AppImage-Datei löschen, dazu die Ordner `~/.local/share/media-leecher-appimage` und `~/.config/media-leecher`.
