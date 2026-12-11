# 🟧 Installation auf Unraid

Dauer: etwa 3 Minuten.

## 1. Template holen
In der Unraid-Oberfläche oben rechts auf das **Terminal-Symbol** (`>_`) klicken und einfügen:
```bash
wget -O /boot/config/plugins/dockerMan/templates-user/my-media-leecher.xml \
  https://raw.githubusercontent.com/zer0de-r00tSec/Media-Leecher/main/packaging/unraid/media-leecher.xml
```
Terminal schließen.

## 2. Container anlegen
1. Reiter **Docker** → unten **Add Container**
2. Bei **Template** → unter *User templates* **Media-Leecher** wählen
3. **Feste Adresse:** die IP deines Unraid-Servers eintragen (steht oben links in der Unraid-Oberfläche, z. B. `192.168.0.7`)
   **Öffentliche URL:** nur ausfüllen, wenn ein Reverse-Proxy/Tunnel mit gültigem Zertifikat davor hängt, z. B. `https://leech.example.org`.
   Media-Leecher prüft beim Start selbst, ob dort ein gültiges Zertifikat liegt, und nimmt dann diese Adresse ohne Port.
   Im Proxy (z. B. Pangolin) als Ziel `http://<Unraid-IP>:8764` eintragen.
4. **Daten:** `/mnt/user/appdata/media-leecher` lassen
5. **Apply** klicken. Das Image wird geladen (1–2 Minuten).

## 3. QR-Code anzeigen
Reiter **Docker** → auf das **Media-Leecher-Symbol** klicken → **Logs**.
Dort stehen QR-Code und Adressen → [[Erster Start|Erster-Start]].

## Aktualisieren
Reiter **Docker** → unten **Check for Updates** → bei Media-Leecher **apply update**.
Einstellungen und Zertifikat liegen in `appdata` und bleiben erhalten.

## Hinweise
- Netzwerk ist **Host**, damit der QR-Code die richtige Adresse zeigt.
- `--shm-size=2g` ist im Template schon gesetzt (Arbeitsordner im RAM).
