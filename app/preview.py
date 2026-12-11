"""Vorschau vor dem Laden: Vorschaubild, Titel, ob es ein Clip ist. Nichts wird gespeichert."""
import base64
import io
import json
import os
import subprocess
import sys
import urllib.request

from . import config, services
from .downloader import _check_url

VIDEO_EXT = ("mp4", "mov", "webm", "mkv", "m3u8")
IMAGE_EXT = ("jpg", "jpeg", "png", "webp", "gif", "heic")
UA = "Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0"


def _env(wd):
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
    env["HOME"] = str(wd)
    return env


def _gallery_dl(url, cookies, wd):
    cmd = [sys.executable, "-I", "-m", "gallery_dl", *config.isolation_gallerydl(wd), "-j", "--range", "1-20",
           *config.cookie_args_gallerydl(url, cookies, wd), url]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60, cwd=wd, env=_env(wd))
    data = json.loads(r.stdout or "[]")
    items = [m for m in data if isinstance(m, list) and m and m[0] == 3]
    if not items:
        return None
    kw0 = items[0][2] if len(items[0]) > 2 else {}
    exts = [(it[2].get("extension") or it[1].rsplit(".", 1)[-1].split("?")[0]).lower() for it in items]
    is_video = any(e in VIDEO_EXT for e in exts)
    thumb = kw0.get("display_url") or kw0.get("thumbnail")
    if not thumb:
        for it, e in zip(items, exts):
            if e in IMAGE_EXT:
                thumb = it[1]
                break
    a = kw0.get("author") or kw0.get("user") or kw0.get("owner")
    author = kw0.get("username") or (a.get("name") or a.get("nick") if isinstance(a, dict) else a)
    title = kw0.get("description") or kw0.get("content") or kw0.get("title") or ""
    return {"title": str(title)[:200], "author": str(author or "")[:80], "count": len(items),
            "is_clip": is_video and all(e in VIDEO_EXT for e in exts), "has_video": is_video, "thumb_url": thumb}


def _yt_dlp(url, cookies, wd):
    cmd = [sys.executable, "-I", "-m", "yt_dlp", *config.isolation_ytdlp(), "-J", "--no-playlist",
           "--ignore-no-formats-error", "--no-warnings", *config.cookie_args_ytdlp(url, cookies, wd), url]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=60, cwd=wd, env=_env(wd))
    if r.returncode != 0 or not r.stdout.strip():
        return None
    info = json.loads(r.stdout)
    entries = [e for e in (info.get("entries") or []) if e] or [info]
    first = entries[0]

    def video(e):
        if e.get("vcodec") not in (None, "none") or e.get("duration") or str(e.get("ext")).lower() in VIDEO_EXT:
            return True
        return any(f.get("vcodec") not in (None, "none") for f in (e.get("formats") or []))

    vids = [video(e) for e in entries]
    return {"title": str(info.get("title") or first.get("title") or info.get("description") or "")[:200],
            "author": str(info.get("uploader") or first.get("uploader") or info.get("channel") or "")[:80],
            "count": len(entries), "is_clip": all(vids), "has_video": any(vids),
            "duration": first.get("duration"), "media_url": first.get("url"),
            "thumb_url": info.get("thumbnail") or first.get("thumbnail")
            or (first.get("url") if str(first.get("ext")).lower() in IMAGE_EXT else None)}


def _thumb_data(url: str | None) -> str | None:
    """Vorschaubild im RAM holen, verkleinern und als data:-URL zurueckgeben."""
    if not url:
        return None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read(10 * 1024 * 1024)
        from PIL import Image

        img = Image.open(io.BytesIO(raw))
        img.thumbnail((640, 640))
        buf = io.BytesIO()
        img.convert("RGB").save(buf, "JPEG", quality=80)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return None


def _frame(media_url: str) -> str | None:
    """Kein Vorschaubild vorhanden: ein Standbild aus dem Video holen (nur im RAM)."""
    try:
        r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-ss", "1", "-i", media_url, "-frames:v", "1",
                            "-vf", "scale=640:-2", "-f", "image2pipe", "-vcodec", "mjpeg", "-"],
                           capture_output=True, timeout=20)
        if r.returncode == 0 and r.stdout:
            return "data:image/jpeg;base64," + base64.b64encode(r.stdout).decode()
    except Exception:
        pass
    return None


def preview(url: str, cookies: str | None) -> dict:
    url, sid = _check_url(url)
    first = services.SERVICES.get(sid, {}).get("first", "yt-dlp")
    order = [_gallery_dl, _yt_dlp] if first == "gallery-dl" else [_yt_dlp, _gallery_dl]
    wd = config.make_workdir()
    info = None
    try:
        for fn in order:
            try:
                info = fn(url, cookies, wd)
            except Exception:
                info = None
            if info:
                break
    finally:
        config.remove_workdir(wd)
    if not info:
        return {"service": sid, "found": False}
    info["thumb"] = _thumb_data(info.pop("thumb_url", None))
    media = info.pop("media_url", None)
    if not info["thumb"] and info.get("has_video") and media:
        info["thumb"] = _frame(media)
    return {"service": sid, "found": True, **info}
