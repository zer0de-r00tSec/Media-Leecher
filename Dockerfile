# Media-Leecher als Docker-Image
#   docker run -d --name media-leecher --network host --shm-size=2g -v media-leecher:/data \
#     -e ML_ADDRESS=192.168.0.7 ghcr.io/zer0de-r00tsec/media-leecher:latest
#   QR-Code und Adressen: docker logs media-leecher
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    XDG_CONFIG_HOME=/data/config \
    TERM=xterm-256color \
    MEDIA_LEECHER_DIST=docker

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg ca-certificates tini \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt \
 && python -m playwright install --with-deps chromium \
 && rm -rf /var/lib/apt/lists/*

COPY . .
RUN chmod +x packaging/docker/entrypoint.sh \
 && rm -rf packaging/appimage packaging/windows .github

VOLUME ["/data"]
EXPOSE 8764 8765
ENTRYPOINT ["/usr/bin/tini", "--", "/app/packaging/docker/entrypoint.sh"]
