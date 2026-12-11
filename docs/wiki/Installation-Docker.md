# 🐳 Installation mit Docker

Für Linux-Server, Raspberry Pi (64 Bit), NAS & Co. Das Image gibt es für **amd64** und **arm64**:
`ghcr.io/zer0de-r00tsec/media-leecher`

## 1. Docker installieren (falls noch nicht da)
```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
```
Danach einmal **ab- und wieder anmelden**.

## 2. Ordner und Compose-Datei anlegen
```bash
mkdir -p ~/media-leecher && cd ~/media-leecher
curl -fsSLO https://raw.githubusercontent.com/zer0de-r00tSec/Media-Leecher/main/docker-compose.yml
```
Die Datei sieht so aus:
```yaml
services:
  media-leecher:
    image: ghcr.io/zer0de-r00tsec/media-leecher:latest
    container_name: media-leecher
    restart: unless-stopped
    network_mode: host
    shm_size: "2gb"
    environment:
      ML_ADDRESS: ""         # z. B. 192.168.0.7, leer = automatisch
    volumes:
      - media-leecher:/data
volumes:
  media-leecher:
```
> 💡 **ML_ADDRESS** auf die feste IP deines Servers setzen (z. B. `192.168.0.7`), dann stimmt der QR-Code sicher.
> Die IP findest du mit `hostname -I`.

## 3. Starten
```bash
docker compose up -d
```

## 4. QR-Code anzeigen
```bash
docker logs media-leecher
```
Dort stehen QR-Code und alle Adressen → [[Erster Start|Erster-Start]].

## Einstellungen (Umgebungsvariablen)
| Variable | Bedeutung |
|---|---|
| `ML_ADDRESS` | feste Adresse für QR-Code und Zertifikat (IP oder `name.local`), leer = automatisch |
| `ML_PUBLIC_URL` | nur hinter einem Reverse-Proxy/Tunnel mit gültigem Zertifikat: öffentliche Adresse, z. B. `https://leech.example.org`. Der QR-Code zeigt sie ohne Port, auf den Geräten ist kein Zertifikat nötig. Ziel im Proxy: `http://<server-ip>:8764` (am einfachsten) oder `https://<server-ip>:8765` (dann Zertifikatsprüfung zum Backend aus) |
| `ML_PORT` | Port der App (HTTPS), Standard 8765. Einrichtungsseite = Port − 1 |
| `ML_ACCESS_KEY` | eigener Zugriffsschlüssel, leer = wird erzeugt |
| `ML_TEMP_DIR` | Arbeitsordner, Standard `/dev/shm` (darum `shm_size: 2gb`) |

Dauerhaft gespeichert wird im Volume `/data`: `settings.json` und das Zertifikat. Bei Updates bleibt beides.

## Ohne Host-Netz (Docker Desktop unter Windows/macOS)
`network_mode: host` weglassen und stattdessen:
```yaml
    ports: ["8764:8764", "8765:8765"]
    environment:
      ML_ADDRESS: "192.168.0.7"   # IP des Rechners im WLAN, PFLICHT
```

## Aktualisieren
```bash
cd ~/media-leecher
docker compose pull && docker compose up -d
```

## Ohne Compose (ein Befehl)
```bash
docker run -d --name media-leecher --restart unless-stopped --network host --shm-size=2g \
  -v media-leecher:/data -e ML_ADDRESS=192.168.0.7 ghcr.io/zer0de-r00tsec/media-leecher:latest
```
