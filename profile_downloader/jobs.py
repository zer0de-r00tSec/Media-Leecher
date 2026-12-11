"""Profil-Downloads, PC nur als Durchreiche (Kompromiss-Version).

- Das Profil lädt auf dem PC komplett fertig, auch wenn das Gerät schläft oder die Seite zu ist.
- Bis ca. 2 GB liegt alles im RAM (/dev/shm). Wird es größer, wechselt der Job während des Laufs
  automatisch auf die Platte (/tmp). Cookies, Cache und Teil-Dateien bleiben immer im RAM.
- Fertig: Download als ZIP (Albumname), wird beim Herunterladen gestreamt, kein Zwischenpacken.
- Spätestens 2 Stunden nach Ende wird alles gelöscht, im RAM wie in /tmp.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

try:
    from app import config as _cfg
except Exception:  # eigenständiger Testbetrieb
    _cfg = None

SETTINGS: dict = getattr(_cfg, "SETTINGS", {}) or {}

SITES = {
    "instagram": {
        "label": "Instagram",
        "pattern": re.compile(r"^(?:https?://)?(?:www\.)?instagram\.com/([A-Za-z0-9._]+)/?(?:(?:reels|tagged)/?)?(?:[?#].*)?$"),
        "parts": {"posts": "Beiträge", "reels": "Reels", "stories": "Stories",
                  "highlights": "Highlights", "tagged": "Markiert", "avatar": "Profilbild"},
        "default": ["posts", "reels", "stories", "highlights"],
        "reserved": {"p", "reel", "reels", "stories", "explore", "accounts", "direct", "tv"},
    },
    "twitter": {
        "label": "X / Twitter",
        "pattern": re.compile(r"^(?:https?://)?(?:www\.|mobile\.)?(?:twitter|x)\.com/([A-Za-z0-9_]+)/?(?:media/?)?(?:[?#].*)?$"),
        "parts": {"media": "Medien (Bilder & Videos)", "timeline": "Timeline inkl. Reposts",
                  "avatar": "Profilbild", "background": "Banner"},
        "default": ["media"],
        "reserved": {"i", "home", "explore", "search", "notifications", "messages", "settings"},
    },
    "facebook": {
        "label": "Facebook",
        "pattern": re.compile(r"^(?:https?://)?(?:www\.|m\.|web\.)?facebook\.com/(?:profile\.php\?id=(\d+)|([A-Za-z0-9.\-]+))/?(?:[?#&].*)?$"),
        "parts": {"photos": "Fotos", "albums": "Alben", "avatar": "Profilbild"},
        "default": ["photos"],
        "reserved": {"watch", "photo", "photo.php", "media", "groups", "events", "marketplace", "reel", "share"},
    },
}

SLEEP = {"download": "1.0-3.0", "request": "2.0-5.0", "extractor": "2.0-4.0", "429": "180"}
if isinstance(SETTINGS.get("profile_sleep"), dict):
    SLEEP.update(SETTINGS["profile_sleep"])
DEBUG = bool(SETTINGS.get("debug"))
if _cfg is not None and hasattr(_cfg, "SETTINGS"):
    DEBUG = bool(_cfg.SETTINGS.get("debug"))   # Protokoll nur mit "debug": true in settings.json
RAM_LIMIT = int(float(SETTINGS.get("profile_ram_limit_mb", 2048)) * 1024 * 1024)   # darüber: auf die Platte
KEEP = int(float(SETTINGS.get("profile_keep_minutes", 120)) * 60)                   # fertige Profile so lange behalten
DISK_RESERVE = 1024 * 1024 * 1024                                                    # 1 GB auf der Platte frei lassen
# Anzeigename des Profils aus den Metadaten (für den Albumnamen)
NAME_FORMAT = {"instagram": "{fullname}", "twitter": "{user[nick]}", "facebook": "{username}"}
NAME_TAG = "@@NAME@@"
WORK_PREFIX = "media-leecher-profil-"

RE_RATE = re.compile(r"429|rate.?limit|too many requests|waiting until", re.I)
RE_LOGIN = re.compile(r"login|log in|logged in|authoriz|authenticat|cookies|checkpoint|challenge|\b401\b", re.I)


def _ram_base() -> Path:
    shm = Path("/dev/shm")
    return shm if shm.is_dir() and os.access(shm, os.W_OK) else Path(tempfile.gettempdir())


def disk_root() -> Path:
    d = SETTINGS.get("profile_disk_dir") or tempfile.gettempdir()
    return Path(d).expanduser()


def make_diskdir() -> Path:
    p = Path(tempfile.mkdtemp(prefix=WORK_PREFIX, dir=disk_root()))
    os.chmod(p, 0o700)
    return p


def make_workdir() -> Path:
    if _cfg and hasattr(_cfg, "make_workdir"):
        p = Path(_cfg.make_workdir())
    else:
        p = Path(tempfile.mkdtemp(prefix=WORK_PREFIX, dir=_ram_base()))
    os.chmod(p, 0o700)
    return p


def remove_workdir(p: Path | None) -> None:
    if not p:
        return
    if _cfg and hasattr(_cfg, "remove_workdir"):
        _cfg.remove_workdir(p)
    shutil.rmtree(p, ignore_errors=True)


def cleanup_stale() -> None:
    """Reste eines abgestürzten Laufs entfernen (die Basis-App räumt ihre eigenen auf)."""
    if not _cfg:
        for p in _ram_base().glob(WORK_PREFIX + "*"):
            shutil.rmtree(p, ignore_errors=True)


def detect(url: str) -> tuple[str, str]:
    url = url.strip()
    for site, s in SITES.items():
        m = s["pattern"].match(url)
        if m:
            account = next(g for g in m.groups() if g)
            if account.lower() in s["reserved"]:
                break
            return site, account
    raise ValueError("Das sieht nicht nach einem Profil-Link von Instagram, X oder Facebook aus. "
                     "Beispiel: https://www.instagram.com/benutzername/")


def profile_url(site: str, account: str) -> str:
    if site == "instagram":
        return f"https://www.instagram.com/{account}/"
    if site == "twitter":
        return f"https://x.com/{account}"
    return (f"https://www.facebook.com/profile.php?id={account}" if account.isdigit()
            else f"https://www.facebook.com/{account}")


@dataclass
class Job:
    url: str
    site: str
    account: str
    parts: list[str]
    limit: int = 0
    only_new: bool = True
    album_mode: str = "display"   # display | account | custom
    album_custom: str = ""
    display_name: str = ""
    owner: str = ""               # Geräte-ID des Browsers, der den Auftrag gestartet hat
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    status: str = "wartet"   # wartet | läuft | pausiert | fertig | fertig mit Fehlern | abgebrochen | fehlgeschlagen
    note: str = ""
    downloaded: int = 0
    skipped: int = 0
    delivered: int = 0
    errors: int = 0
    current: str = ""
    created: float = field(default_factory=time.time)
    started: float = 0.0
    finished: float = 0.0
    diskdir: Path | None = None                            # gesetzt, sobald auf die Platte gewechselt wurde
    zip_downloads: int = 0
    log: deque = field(default_factory=lambda: deque(maxlen=60))
    pending: dict = field(default_factory=dict)            # file_id -> Path (fertige Dateien)
    new_keys: list = field(default_factory=list)           # für die "Nur Neues"-Liste des Geräts
    workdir: Path | None = None
    cookies: str = ""
    known: list = field(default_factory=list)
    _proc: subprocess.Popen | None = None
    _cancel: bool = False
    _stopped: bool = False
    _no_switch: bool = False

    @property
    def album(self) -> str:
        if self.album_mode == "custom" and self.album_custom.strip():
            name = self.album_custom
        elif self.album_mode == "display" and self.display_name:
            name = self.display_name
        else:
            name = self.account
        name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", name).strip(" .")
        return name[:80] or self.account

    @property
    def active(self) -> bool:
        return self.status in ("wartet", "läuft", "pausiert")

    def pending_bytes(self) -> int:
        total = 0
        for p in list(self.pending.values()):
            try:
                total += p.stat().st_size
            except OSError:
                pass
        return total

    def public(self) -> dict:
        elapsed = (self.finished or time.time()) - self.started if self.started else 0
        return {
            "id": self.id, "url": self.url, "site": self.site, "site_label": SITES[self.site]["label"],
            "account": self.account, "parts": [SITES[self.site]["parts"].get(p, p) for p in self.parts],
            "limit": self.limit, "only_new": self.only_new, "status": self.status, "note": self.note,
            "downloaded": self.downloaded, "skipped": self.skipped, "delivered": self.delivered,
            "pending": len(self.pending), "pending_mb": round(self.pending_bytes() / 1048576, 1),
            "errors": self.errors, "current": self.current if DEBUG else "", "elapsed": round(elapsed),
            "progress": (min(1.0, (self.downloaded + self.skipped) / self.limit) if self.limit else None),
            "album": self.album, "display_name": self.display_name,
            "buffer_full": self._stopped,
            "storage": ("Platte (/tmp)" if self.diskdir else "RAM") if DEBUG else "",
            "expires": (self.finished + KEEP) if (self.finished and self.pending) else None,
            "zip_downloads": self.zip_downloads,
            "keys_ready": (not self.active) and bool(self.new_keys), "log": list(self.log)[-15:] if DEBUG else [],
        }


def ram_limit(job: Job) -> int:
    """Grenze für den RAM: Einstellung (2 GB), aber höchstens 70 % des freien RAM-Speichers."""
    try:
        free = shutil.disk_usage(job.workdir or _ram_base()).free
    except OSError:
        return RAM_LIMIT
    return min(RAM_LIMIT, job.pending_bytes() + int(free * 0.7))


class Queue:
    def __init__(self) -> None:
        self.jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._wake = threading.Event()
        cleanup_stale()
        threading.Thread(target=self._worker, daemon=True, name="profil-worker").start()
        threading.Thread(target=self._janitor, daemon=True, name="profil-janitor").start()

    # ---------- API ----------
    def add(self, url: str, parts: list[str] | None, limit: int, only_new: bool,
            cookies: str = "", known: list[str] | None = None,
            album_mode: str = "display", album_custom: str = "", owner: str = "") -> Job:
        site, account = detect(url)
        allowed = SITES[site]["parts"]
        parts = [p for p in (parts or SITES[site]["default"]) if p in allowed] or SITES[site]["default"]
        with self._lock:
            for j in self.jobs.values():
                if j.owner == owner and j.site == site and j.account.lower() == account.lower() and j.active:
                    raise ValueError(f"{account} ist schon in der Warteschlange.")
            job = Job(url=profile_url(site, account), site=site, account=account, parts=parts,
                      limit=max(0, int(limit or 0)), only_new=bool(only_new),
                      cookies=cookies or "", known=[k for k in (known or []) if isinstance(k, str)],
                      album_mode=album_mode if album_mode in ("display", "account", "custom") else "display",
                      album_custom=(album_custom or "")[:120], owner=owner)
            if job.album_mode == "custom" and not job.album_custom.strip():
                del self.jobs[job.id]
                raise ValueError("Bitte einen eigenen Albumnamen eingeben.")
            self.jobs[job.id] = job
        self._wake.set()
        return job

    def get(self, job_id: str) -> Job:
        return self.jobs[job_id]

    def cancel(self, job_id: str) -> Job:
        job = self.get(job_id)
        job._cancel = True
        if job.status == "wartet":
            job.status, job.finished, job.note = "abgebrochen", time.time(), "Abgebrochen."
            self._discard(job)
        elif job._proc and job._proc.poll() is None:
            self._resume(job)
            job._proc.terminate()
        return job

    def next_file(self, job_id: str) -> tuple[str, Path] | None:
        job = self.get(job_id)
        for fid, p in list(job.pending.items()):
            if p.exists():
                return fid, p
            job.pending.pop(fid, None)
        return None

    def ack(self, job_id: str, file_id: str) -> Job:
        job = self.get(job_id)
        p = job.pending.pop(file_id, None)
        if p:
            p.unlink(missing_ok=True)
            job.delivered += 1
        if not job.active and not job.pending:
            self._discard(job)
        return job

    def forget(self, job_id: str) -> None:
        job = self.jobs.pop(job_id, None)
        if job:
            if job.active:
                self.cancel(job_id)
            self._discard(job)

    def list(self, owner: str) -> list[dict]:
        return [j.public() for j in sorted(self.jobs.values(), key=lambda j: j.created, reverse=True)
                if owner and j.owner == owner]

    # ---------- intern ----------
    def _discard(self, job: Job) -> None:
        """Arbeitsordner (RAM) samt Cookies, Archiv und Restdateien löschen."""
        job.pending.clear()
        job.cookies, job.known = "", []
        if job.workdir:
            remove_workdir(job.workdir)
            job.workdir = None
        if job.diskdir:
            shutil.rmtree(job.diskdir, ignore_errors=True)
            job.diskdir = None

    def _pause(self, job: Job) -> None:
        if job._proc and not job._stopped and hasattr(signal, "SIGSTOP"):
            job._proc.send_signal(signal.SIGSTOP)
            job._stopped, job.status = True, "pausiert"
            job.note = ("Pausiert: Auf der Platte ist kaum noch Platz. Lade den bisherigen Teil als ZIP herunter "
                        "und tippe dann „Weiter laden“.")

    def _resume(self, job: Job) -> None:
        if job._proc and job._stopped and hasattr(signal, "SIGCONT"):
            job._proc.send_signal(signal.SIGCONT)
            job._stopped, job.status, job.note = False, "läuft", "Lade …"

    def _switch_to_disk(self, job: Job) -> None:
        """RAM wird zu voll: neue Dateien ab jetzt nach /tmp. Fertige Dateien bleiben, wo sie sind."""
        if not job.workdir or job.diskdir or job._no_switch:
            return
        # Ohne RAM-Disk (Windows, macOS, kein /dev/shm) liegt alles ohnehin schon auf der Platte.
        if os.name == "nt" or not str(job.workdir).startswith("/dev/shm"):
            job._no_switch = True
            return
        was_stopped = job._stopped
        if job._proc and not was_stopped and hasattr(signal, "SIGSTOP"):
            job._proc.send_signal(signal.SIGSTOP)
        try:
            files, ram_files = job.workdir / "files", job.workdir / "files-ram"
            job.diskdir = make_diskdir()
            files.rename(ram_files)
            try:
                os.symlink(job.diskdir, files)
            except OSError:   # Symlinks nicht erlaubt: im RAM weitermachen
                ram_files.rename(files)
                shutil.rmtree(job.diskdir, ignore_errors=True)
                job.diskdir, job._no_switch = None, True
                return
            for fid, p in list(job.pending.items()):
                try:
                    job.pending[fid] = ram_files / p.relative_to(files)
                except ValueError:
                    pass
            job.log.append(f"[media-leecher][info] Über {RAM_LIMIT // 1048576} MB: wechsle auf die Platte ({disk_root()})")
        finally:
            if job._proc and not was_stopped and hasattr(signal, "SIGCONT"):
                job._proc.send_signal(signal.SIGCONT)

    def _janitor(self) -> None:
        while True:
            time.sleep(1)
            now = time.time()
            for job in list(self.jobs.values()):
                for d in (job.workdir, job.diskdir):
                    if d:
                        try:   # "frisch" halten, damit die Aufräumroutine der Basis-App nichts zu früh löscht
                            os.utime(d)
                        except OSError:
                            pass
                if job._proc and job._proc.poll() is None:
                    size = job.pending_bytes()
                    if not job.diskdir and size > ram_limit(job):
                        self._switch_to_disk(job)
                    elif job.diskdir:
                        try:
                            free = shutil.disk_usage(job.diskdir).free
                        except OSError:
                            free = DISK_RESERVE * 2
                        if free < DISK_RESERVE:
                            self._pause(job)
                if not job.active and job.finished and job.pending and now - job.finished > KEEP:
                    self._discard(job)
                    job.note = "Abgelaufen: nach 2 Stunden automatisch vom PC gelöscht."
                if not job.active and job.finished and now - job.finished > KEEP * 3:
                    self.jobs.pop(job.id, None)

    def resume(self, job_id: str) -> Job:
        """Nach „Teil herunterladen“: bisherige Dateien löschen und weiterladen."""
        job = self.get(job_id)
        for fid in list(job.pending):
            self.ack(job_id, fid)
        self._resume(job)
        return job

    def _next(self) -> Job | None:
        with self._lock:
            waiting = [j for j in self.jobs.values() if j.status == "wartet"]
            return min(waiting, key=lambda j: j.created) if waiting else None

    def _worker(self) -> None:
        while True:
            job = self._next()
            if not job:
                self._wake.wait(5)
                self._wake.clear()
                continue
            try:
                self._run(job)
            except Exception as e:
                job.status, job.note, job.finished = "fehlgeschlagen", f"Interner Fehler: {e}", time.time()
                self._discard(job)

    def _isolation(self, wd: Path) -> list[str]:
        """gallery-dl darf nichts auf die Platte schreiben (Config, Cache)."""
        fn = getattr(_cfg, "isolation_gallerydl", None)
        if fn:
            return list(fn(wd))
        return ["--config-ignore", "--cache-file", str(wd / "gdl-cache.sqlite3")]

    def _extra_config(self, wd: Path) -> Path:
        """Teil-Dateien (.part) immer im RAM, damit der Wechsel auf die Platte nie halbe Dateien trifft."""
        (wd / "parts").mkdir(exist_ok=True)
        f = wd / "gdl-extra.json"
        f.write_text(json.dumps({"downloader": {"part-directory": str(wd / "parts")}}), encoding="utf-8")
        return f

    def _cookie_args(self, job: Job, wd: Path) -> list[str]:
        fn = getattr(_cfg, "cookie_args_gallerydl", None)
        if fn:
            return list(fn(job.url, job.cookies, wd))
        if not job.cookies.strip():
            return []
        f = wd / "cookies.txt"
        text = job.cookies if job.cookies.lstrip().startswith("#") else "# Netscape HTTP Cookie File\n" + job.cookies
        f.write_text(text, encoding="utf-8")
        os.chmod(f, 0o600)
        return ["--cookies", str(f)]

    def _archive(self, job: Job, wd: Path) -> Path:
        """Temporäres Archiv aus der Liste des Geräts (für 'Nur Neues' und Fortsetzen)."""
        db = wd / "archiv.sqlite3"
        con = sqlite3.connect(db)
        con.execute("CREATE TABLE IF NOT EXISTS archive (entry TEXT PRIMARY KEY) WITHOUT ROWID")
        con.executemany("INSERT OR IGNORE INTO archive (entry) VALUES (?)", [(k,) for k in job.known])
        con.commit()
        con.close()
        return db

    def command(self, job: Job, wd: Path, files: Path, archive: Path) -> list[str]:
        cmd = [sys.executable, "-I", "-u", "-m", "gallery_dl", "--no-colors", *self._isolation(wd),
               "-d", str(files), "-o", "directory=[]",
               # Dateiname mit Plattform/Konto, damit am Handy alles eindeutig ist
               "-o", "filename=" + job.site + "_" + job.account.replace("{", "").replace("}", "")
               + "_{filename}.{extension}",
               "--download-archive", str(archive),
               "--sleep", SLEEP["download"], "--sleep-request", SLEEP["request"],
               "--sleep-extractor", SLEEP["extractor"], "--sleep-429", SLEEP["429"],
               "-R", "6", "--http-timeout", "60",
               "-o", "include=" + ",".join(job.parts), "-o", "videos=true",
               "--Print", "prepare:" + NAME_TAG + NAME_FORMAT[job.site],
               "--config-json", str(self._extra_config(wd)),
               *self._cookie_args(job, wd)]
        if job.limit:
            cmd += ["--range", f"1-{job.limit}"]
        if job.only_new:
            cmd += ["-A", "20"]
        cmd.append(job.url)
        return cmd

    def _run(self, job: Job) -> None:
        job.status, job.started, job.note = "läuft", time.time(), "Starte …"
        wd = job.workdir = make_workdir()
        files = wd / "files"
        files.mkdir()
        archive = self._archive(job, wd)
        known = set(job.known)
        env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8",
                   HOME=str(wd), XDG_CACHE_HOME=str(wd), XDG_CONFIG_HOME=str(wd))
        proc = subprocess.Popen(self.command(job, wd, files, archive), stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                                bufsize=1, env=env, cwd=wd,
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        job._proc = proc
        login_problem = False

        def read_err() -> None:
            nonlocal login_problem
            for line in proc.stderr:  # type: ignore[union-attr]
                line = line.rstrip()
                if not line:
                    continue
                job.log.append(line.replace(str(wd), "…"))
                if "[error]" in line.lower():
                    job.errors += 1
                    if RE_LOGIN.search(line):
                        login_problem = True
                if RE_RATE.search(line):
                    job.note = "Rate-Limit der Plattform, warte automatisch …"

        t = threading.Thread(target=read_err, daemon=True)
        t.start()
        for line in proc.stdout:  # type: ignore[union-attr]
            line = line.rstrip()
            if not line:
                continue
            if line.startswith(NAME_TAG):
                v = line[len(NAME_TAG):].strip()
                if v and v != "None" and not job.display_name:
                    job.display_name = v[:120]
                continue
            if line.startswith("# "):
                job.skipped += 1
                job.current = Path(line[2:]).name
                job.note = "Überspringe Bekanntes …"
            else:
                p = Path(line)
                job.downloaded += 1
                job.current = p.name
                if not job._stopped:
                    job.note = "Lade …"
                job.pending[uuid.uuid4().hex[:12]] = p
        rc = proc.wait()
        t.join(timeout=5)
        job._proc, job._stopped, job.finished = None, False, time.time()
        try:
            con = sqlite3.connect(archive)
            job.new_keys = [r[0] for r in con.execute("SELECT entry FROM archive") if r[0] not in known]
            con.close()
        except sqlite3.Error:
            job.new_keys = []
        for f in (wd / "cookies.txt", wd / "gdl-cache.sqlite3", archive):   # Cookies sofort weg, nicht erst mit den Dateien
            f.unlink(missing_ok=True)
        job.cookies = ""

        if job._cancel:
            job.status = "abgebrochen"
            job.note = "Abgebrochen. Das bisher Geladene liegt als ZIP bereit."
        elif not job.errors and (rc == 0 or job.downloaded + job.skipped):
            job.status, job.note = "fertig", "Fertig."
        elif job.downloaded + job.skipped:
            job.status, job.note = "fertig mit Fehlern", f"Fertig, {job.errors} Dateien ließen sich nicht laden."
        else:
            job.status = "fehlgeschlagen"
            job.note = ("Kein Zugriff: Bitte in der App für diese Plattform anmelden (Cookies)."
                        if login_problem else "Fehlgeschlagen. Ist das Profil öffentlich bzw. bist du angemeldet?")
        if not job.pending:
            self._discard(job)
        else:
            for f in (wd / "gdl-extra.json",):
                f.unlink(missing_ok=True)
            shutil.rmtree(wd / "parts", ignore_errors=True)


QUEUE = Queue()
