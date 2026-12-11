#!/bin/sh
# Startet Media-Leecher im Container. Dauerhafte Daten liegen in /data:
#   /data/settings.json  Einstellungen (Port, Zugriffsschluessel, Adresse)
#   /data/config/        Zertifikat (CA), bleibt bei Updates gleich
# Umgebungsvariablen (optional, ueberschreiben settings.json):
#   ML_ADDRESS     feste Adresse fuer QR-Code und Zertifikat (IP oder name.local)
#   ML_PUBLIC_URL  oeffentliche https-Adresse hinter Reverse-Proxy/Tunnel (z. B. https://leech.example.org),
#                  Proxy-Ziel http://<host>:8764 oder https://<host>:8765
#   ML_PORT        Port der App (HTTPS), Einrichtungsseite = ML_PORT - 1. Standard 8765
#   ML_ACCESS_KEY  eigener Zugriffsschluessel
#   ML_TEMP_DIR    Arbeitsordner, Standard /dev/shm (dann --shm-size=2g setzen)
set -e
echo "Media-Leecher $(cat /app/VERSION 2>/dev/null) startet …"
mkdir -p /data/config
ln -sf /data/settings.json /app/settings.json
python - <<'PY'
import json, os
p = "/data/settings.json"
d = json.load(open(p)) if os.path.exists(p) else {}
for env, key, conv in (("ML_ADDRESS", "address", str), ("ML_PUBLIC_URL", "public_url", str), ("ML_PORT", "port", int),
                       ("ML_ACCESS_KEY", "access_key", str), ("ML_TEMP_DIR", "temp_dir", str)):
    v = os.environ.get(env)
    if v is None or (v == "" and key not in ("address", "public_url")):
        continue
    d[key] = conv(v)  # ML_ADDRESS="" setzt bewusst auf automatisch zurueck
d["host"] = "0.0.0.0"
open(p, "w").write(json.dumps(d, indent=2, ensure_ascii=False))
os.chmod(p, 0o600)
PY
cd /app
echo "Einstellungen: /data/settings.json · Zertifikat: /data/config/media-leecher/certs"
exec python -u -m app.server "$@"
