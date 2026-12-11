"""Laedt einzelne Beitraege per gallery-dl bzw. yt-dlp in einen temporaeren Arbeitsordner.

Alles liegt nur im RAM bzw. im Arbeitsordner und wird geloescht, sobald der Client die Dateien
abgeholt hat, der Auftrag entfernt wird oder die Frist (temp_ttl_minutes) ablaeuft.
"""
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

from . import config, services

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
MEDIA_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic", ".mp4", ".mov", ".webm", ".mkv", ".m4a", ".mp3"}

JOBS: dict[str, dict] = {}
_LOCK = threading.Lock()


NotASinglePost = services.NotASinglePost
VIDEO_EXT = {".mp4", ".mov", ".webm", ".mkv"}


def _run(cmd: list[str], job: dict, outdir: Path) -> list[Path]:
    """Startet ein Tool, sammelt Protokoll (nur im RAM) und die gemeldeten Dateien."""
    shown = []
    for c in cmd[3:]:
        if str(job["workdir"]) in c:
            c = c.replace(str(job["workdir"]), "<temp>")
        shown.append(c)
    job["log"].append("$ " + " ".join(shown))
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
    env["HOME"] = str(job["workdir"])  # falls ein Tool doch etwas ins Home schreiben will: landet im Temp-Ordner
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
                            cwd=job["workdir"], env=env)
    job["proc"] = proc
    paths = []
    for raw in proc.stdout:
        line = ANSI.sub("", raw).rstrip().replace(str(job["workdir"]), "<temp>")
        if not line:
            continue
        candidate = (line[2:] if line.startswith("# ") else line).replace("<temp>", str(job["workdir"]))
        p = Path(candidate)
        if p.is_absolute() and p.suffix.lower() in MEDIA_EXT and p.exists() and p.is_relative_to(outdir):
            paths.append(p)
            job["log"].append("geladen: " + p.name)
        else:
            job["log"].append(line[:500])
        del job["log"][:-200]
    proc.wait()
    job["proc"] = None
    if proc.returncode != 0 and not paths:
        raise RuntimeError(f"Exit-Code {proc.returncode}")
    return paths


def _gallery_dl(job: dict, outdir: Path) -> list[Path]:
    wd = job["workdir"]
    cmd = [sys.executable, "-I", "-m", "gallery_dl", *config.isolation_gallerydl(wd),
           "-d", str(outdir), "--range", "1-100",
           *config.cookie_args_gallerydl(job["url"], job["cookies"], wd), job["url"]]
    return _run(cmd, job, outdir)


def _yt_dlp(job: dict, outdir: Path) -> list[Path]:
    wd = job["workdir"]
    if job["mode"] == "audio":
        fmt = ["-f", "bestaudio/best", "-x", "--audio-format", "mp3", "--audio-quality", "0"]
    else:
        # Handyfreundlich: wenn moeglich MP4 mit AAC
        fmt = ["-S", "ext:mp4:m4a", "--merge-output-format", "mp4"]
    cmd = [sys.executable, "-I", "-m", "yt_dlp", *config.isolation_ytdlp(), "--no-playlist", "--no-simulate",
           "--print", "after_move:filepath", "-P", str(outdir), "-P", f"temp:{wd}/part",
           "-o", "%(uploader_id,uploader,channel|unbekannt)s_%(id)s.%(ext)s", *fmt,
           *config.cookie_args_ytdlp(job["url"], job["cookies"], wd), job["url"]]
    return _run(cmd, job, outdir)


def _to_mp3(files: list[Path], job: dict) -> list[Path]:
    """Nur Ton, wenn das Video ueber gallery-dl kam: Tonspur mit ffmpeg herausziehen."""
    out = []
    for f in files:
        if f.suffix.lower() not in VIDEO_EXT:
            continue
        mp3 = f.with_suffix(".mp3")
        r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(f), "-vn", "-q:a", "0", str(mp3)],
                           capture_output=True, text=True)
        f.unlink(missing_ok=True)
        if r.returncode == 0 and mp3.exists():
            out.append(mp3)
            job["log"].append("Ton herausgezogen: " + mp3.name)
        else:
            job["log"].append("ffmpeg: " + (r.stderr.strip()[:300] or "fehlgeschlagen"))
    return out


def _work(job: dict) -> None:
    first = services.SERVICES.get(job["platform"], {}).get("first", "yt-dlp")
    order = [_gallery_dl, _yt_dlp] if first == "gallery-dl" else [_yt_dlp, _gallery_dl]
    if job["mode"] == "audio":
        order = [_yt_dlp, _gallery_dl]
    outdir = job["workdir"] / "files"
    outdir.mkdir()
    try:
        for tool in order:
            if job["state"] == "cancelled":
                return
            try:
                files = tool(job, outdir)
                if files and job["mode"] == "audio" and tool is _gallery_dl:
                    files = _to_mp3(files, job)
                if files:
                    job["files"] = [{"name": p.name, "path": p, "size": p.stat().st_size} for p in dict.fromkeys(files)]
                    job["state"] = "done"
                    return
                job["log"].append(f"{tool.__name__.strip('_')}: keine Datei gefunden, versuche Alternative ...")
            except Exception as e:
                job["log"].append(f"{tool.__name__.strip('_')} fehlgeschlagen: {e}")
        job["state"] = "error"
        job["error"] = ("Keine Medien gefunden. Ist der Link richtig und ist unter „Konten“ ein gültiger Login hinterlegt?"
                        if job["mode"] != "audio" else "Keine Tonspur gefunden.")
    finally:
        # Login-Daten sofort vergessen, nicht erst beim Aufraeumen
        job["cookies"] = None
        (job["workdir"] / "cookies.txt").unlink(missing_ok=True)
        for f in job["workdir"].glob("gdl-cache.sqlite3*"):
            f.unlink(missing_ok=True)
        job["finished"] = time.time()
        if job["state"] != "done":
            config.remove_workdir(job["workdir"])


def _check_url(url: str) -> tuple[str, str]:
    url = url.strip()
    if not re.match(r"^https?://", url):
        raise ValueError("Bitte einen vollständigen Link einfügen (https://...).")
    sid = services.detect(url)
    services.check_single(url, sid)
    return url, sid


def start(url: str, cookies: str | None, mode: str = "av", owner: str = "") -> dict:
    url, platform = _check_url(url)
    job = {"id": uuid.uuid4().hex[:12], "owner": owner, "url": url, "platform": platform, "state": "running",
           "mode": "audio" if mode == "audio" else "av",
           "log": [], "files": [], "error": None, "started": time.time(), "finished": None,
           "cookies": cookies, "workdir": config.make_workdir(), "proc": None, "fetched": set()}
    with _LOCK:
        JOBS[job["id"]] = job
    threading.Thread(target=_work, args=(job,), daemon=True).start()
    return job


def remove(job_id: str) -> None:
    with _LOCK:
        job = JOBS.pop(job_id, None)
    if not job:
        return
    job["state"] = "cancelled" if job["state"] == "running" else job["state"]
    if job.get("proc"):
        job["proc"].kill()
    config.remove_workdir(job["workdir"])


def mark_fetched(job: dict, index: int) -> None:
    """Hat der Client alle Dateien heruntergeladen, wird der Auftrag samt Dateien geloescht."""
    job["fetched"].add(index)
    if len(job["fetched"]) >= len(job["files"]):
        # kurz warten, damit die Auslieferung sicher fertig ist
        threading.Timer(30, remove, args=(job["id"],)).start()


def reaper() -> None:
    """Raeumt abgelaufene Auftraege auf (laeuft im Hintergrund)."""
    while True:
        time.sleep(60)
        now = time.time()
        for j in list(JOBS.values()):
            if j["finished"] and now - j["finished"] > config.TTL:
                remove(j["id"])
        config.cleanup_stale(max_age=config.TTL + 3600)


def remove_all() -> None:
    for jid in list(JOBS):
        remove(jid)
