"""FastAPI-Router für Profil-Downloads (PC nur als Durchreiche)."""
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
import time
import zipfile
from urllib.parse import quote

from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import BaseModel

from .jobs import QUEUE, SITES, detect

try:
    from app.config import require_key
except Exception:  # eigenständiger Testbetrieb ohne Schlüssel
    def require_key() -> None:
        return None

try:
    from app.config import device_id
except Exception:
    def device_id(conn) -> str:
        dev = conn.cookies.get("dev") or ""
        return dev if len(dev) >= 16 else ""

STATIC = Path(__file__).resolve().parent / "static"
router = APIRouter()
api = APIRouter(prefix="/api/profile", dependencies=[Depends(require_key)])


class NewJob(BaseModel):
    url: str
    parts: list[str] | None = None
    limit: int = 0
    only_new: bool = True
    cookies: str = ""                 # Netscape-Text vom Gerät, nur für diese Plattform
    known: list[str] | None = None    # "Nur Neues"-Liste vom Gerät
    album_mode: str = "display"       # display (Anzeigename) | account | custom
    album_custom: str = ""


class AckMany(BaseModel):
    file_ids: list[str]


@router.get("/profile/tab.js", include_in_schema=False)
def tab_js():
    return FileResponse(STATIC / "tab.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@api.get("/sites")
def sites():
    return {k: {"label": v["label"], "parts": v["parts"], "default": v["default"]} for k, v in SITES.items()}


@api.get("/check")
def check(url: str):
    try:
        site, account = detect(url)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"site": site, "account": account}


@api.get("/jobs")
def jobs(request: Request):
    return {"jobs": QUEUE.list(device_id(request))}


@api.post("/jobs")
def add(job: NewJob, request: Request):
    owner = device_id(request)
    if not owner:
        raise HTTPException(400, "Geräte-Kennung fehlt. Bitte die Seite neu laden.")
    try:
        return QUEUE.add(job.url, job.parts, job.limit, job.only_new, job.cookies, job.known,
                         job.album_mode, job.album_custom, owner).public()
    except ValueError as e:
        raise HTTPException(400, str(e))


def _job(job_id: str, request: Request):
    """Nur Aufträge dieses Geräts; fremde werden wie nicht vorhanden behandelt."""
    job = QUEUE.jobs.get(job_id)
    owner = device_id(request)
    if not job or not owner or job.owner != owner:
        raise HTTPException(404, "Auftrag nicht gefunden")
    return job


@api.post("/jobs/{job_id}/cancel")
def cancel(job_id: str, request: Request):
    _job(job_id, request)
    return QUEUE.cancel(job_id).public()


@api.delete("/jobs/{job_id}")
def forget(job_id: str, request: Request):
    _job(job_id, request)
    QUEUE.forget(job_id)
    return {"ok": True}


@api.get("/jobs/{job_id}/files")
def list_files(job_id: str, request: Request):
    """Alle fertigen, noch nicht abgeholten Dateien (zum parallelen Abholen)."""
    job = _job(job_id, request)
    out = []
    for fid, p in list(job.pending.items()):
        try:
            out.append({"file_id": fid, "name": p.name, "size": p.stat().st_size})
        except OSError:
            job.pending.pop(fid, None)
    return {"album": job.album, "files": out}


@api.post("/jobs/{job_id}/ack")
def ack_many(job_id: str, body: AckMany, request: Request):
    _job(job_id, request)
    for fid in body.file_ids:
        QUEUE.ack(job_id, fid)
    return QUEUE.get(job_id).public()


class _Sink:
    """Schreibziel für zipfile, das die Bytes direkt an den Browser weiterreicht (nicht spulbar)."""
    def __init__(self):
        self.buf = bytearray()

    def write(self, b):
        self.buf += b
        return len(b)

    def flush(self):
        pass

    def take(self) -> bytes:
        out = bytes(self.buf)
        self.buf.clear()
        return out


def _zip_stream(job):
    sink = _Sink()
    album = job.album
    with zipfile.ZipFile(sink, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as zf:
        for fid, p in list(job.pending.items()):
            try:
                info = zipfile.ZipInfo.from_file(p, f"{album}/{p.name}")
            except OSError:
                continue
            info.compress_type = zipfile.ZIP_STORED
            with open(p, "rb") as src, zf.open(info, "w", force_zip64=True) as dst:
                while chunk := src.read(1 << 20):
                    dst.write(chunk)
                    if len(sink.buf) >= 1 << 20:
                        yield sink.take()
            yield sink.take()
    yield sink.take()


@api.get("/jobs/{job_id}/zip")
def get_zip(job_id: str, request: Request):
    """Alles bisher Geladene als ZIP <Album>.zip, ohne Zwischenpacken auf dem PC."""
    job = _job(job_id, request)
    if not job.pending:
        raise HTTPException(404, "Keine Dateien (mehr) vorhanden.")
    job.zip_downloads += 1
    name = f"{job.album}.zip"
    return StreamingResponse(_zip_stream(job), media_type="application/zip", headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}",
        "Cache-Control": "no-store"})


@api.post("/jobs/{job_id}/resume")
def resume(job_id: str, request: Request):
    """Bisherigen Teil vom PC löschen und weiterladen (nach Pause wegen voller Platte)."""
    _job(job_id, request)
    return QUEUE.resume(job_id).public()


@api.get("/jobs/{job_id}/next")
def next_file(job_id: str, request: Request):
    _job(job_id, request)
    nf = QUEUE.next_file(job_id)
    if not nf:
        return Response(status_code=204)
    fid, p = nf
    return {"file_id": fid, "name": p.name, "size": p.stat().st_size}


@api.get("/jobs/{job_id}/file/{file_id}")
def get_file(job_id: str, file_id: str, request: Request):
    job = _job(job_id, request)
    p = job.pending.get(file_id)
    if not p or not p.exists():
        raise HTTPException(404, "Datei nicht (mehr) vorhanden")
    return FileResponse(p, filename=p.name, headers={"Cache-Control": "no-store"})


@api.post("/jobs/{job_id}/ack/{file_id}")
def ack(job_id: str, file_id: str, request: Request):
    _job(job_id, request)
    return QUEUE.ack(job_id, file_id).public()


@api.get("/jobs/{job_id}/keys")
def keys(job_id: str, request: Request):
    job = _job(job_id, request)
    return {"site": job.site, "account": job.account, "keys": job.new_keys}


router.include_router(api)
