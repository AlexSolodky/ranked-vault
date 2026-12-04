"""RankVault Studio web app: `python -m ranked_vault studio` then open http://127.0.0.1:8765

A small FastAPI server over the engine. Long work (imports, renders) runs as background jobs the
page polls. Everything is stored as plain files under the Studio home folder, so Claude can create
and render the same projects from the command line.
"""
from __future__ import annotations

import json
import threading
import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response

from . import engine, library
from .graphics import FONTS
from .project import COMP_PRESETS, NUM_COLORS, PRESETS, Project, load, new_id

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="RankVault Studio")
pool = ThreadPoolExecutor(max_workers=2)
jobs: dict[str, dict] = {}
_crops: dict = {}          # picture-box / burned-text cache for previews
_lock = threading.Lock()


def _job(kind: str, fn, *args) -> str:
    jid = uuid.uuid4().hex[:10]
    job = {"id": jid, "kind": kind, "status": "running", "progress": 0.0, "log": [], "result": None,
           "error": None, "started": time.time()}
    jobs[jid] = job

    def log(msg, frac=None):
        job["log"].append(str(msg))
        if frac is not None:
            job["progress"] = float(frac)

    def run():
        try:
            job["result"] = fn(log, *args)
            job["status"] = "done"
            job["progress"] = 1.0
        except Exception as e:  # report to the page
            job["status"] = "error"
            job["error"] = f"{e.__class__.__name__}: {e}"
            job["log"].append(traceback.format_exc()[-1500:])
    pool.submit(run)
    return jid


def _proj_path(pid: str) -> Path:
    if "/" in pid or ".." in pid:
        raise HTTPException(400, "bad id")
    return library.home() / "projects" / f"{pid}.json"


def _load(pid: str) -> Project:
    p = _proj_path(pid)
    if not p.exists():
        raise HTTPException(404, "no such project")
    return load(p)


def _allowed(path: Path) -> bool:
    """Only serve files under the Studio home (plus RV_STUDIO_ROOTS, ':'-separated) or a library clip."""
    import os
    path = path.resolve()
    roots = [library.home().resolve()] + [Path(r).resolve() for r in os.environ.get("RV_STUDIO_ROOTS", "").split(":") if r]
    return any(path.is_relative_to(r) for r in roots)


# --------------------------------------------------------------------------- pages and media

@app.get("/", response_class=HTMLResponse)
def index():
    return (STATIC / "index.html").read_text()


@app.get("/static/{name}")
def static(name: str):
    f = STATIC / name
    if not f.exists() or "/" in name:
        raise HTTPException(404)
    return FileResponse(f)


@app.get("/fonts/{name}")
def fonts(name: str):
    f = Path(__file__).resolve().parents[2] / "assets" / "fonts" / name
    if not f.exists() or "/" in name:
        raise HTTPException(404)
    return FileResponse(f)


@app.get("/media")
def media(path: str):
    f = Path(path)
    if not f.exists() or not _allowed(f):
        raise HTTPException(404)
    return FileResponse(f)


# --------------------------------------------------------------------------- settings

@app.get("/api/config")
def config():
    return {"presets": PRESETS, "comp_presets": COMP_PRESETS, "fonts": list(FONTS), "num_colors": list(NUM_COLORS),
            "home": str(library.home())}


# --------------------------------------------------------------------------- library

@app.get("/api/library")
def lib():
    return library.list_clips()


@app.post("/api/import")
async def import_link(req: Request):
    body = await req.json()
    urls = [u.strip() for u in str(body.get("url", "")).replace(",", "\n").split() if u.strip().startswith("http")]
    if not urls:
        raise HTTPException(400, "paste a TikTok, Instagram or YouTube link")

    def work(log, urls):
        out = []
        for i, u in enumerate(urls):
            log(f"importing {i + 1}/{len(urls)}", i / len(urls))
            out.append(library.import_url(u, log=lambda m: log(m)))
        return out
    return {"job": _job("import", work, urls)}


@app.post("/api/upload")
async def upload(file: UploadFile):
    dst = library.clips_dir() / ("upload-" + "".join(ch for ch in (file.filename or "clip.mp4")
                                                       if ch.isalnum() or ch in "._-"))
    with dst.open("wb") as f:
        while chunk := await file.read(1 << 20):
            f.write(chunk)
    return {"job": _job("analyse", lambda log, p: library.analyse(p, {"platform": "upload",
                                                                        "title": Path(p).stem}), dst)}


@app.delete("/api/library")
def lib_delete(path: str):
    f = Path(path)
    if not _allowed(f):
        raise HTTPException(403)
    for x in (f, f.with_suffix(".json")):
        x.unlink(missing_ok=True)
    return {"ok": True}


# --------------------------------------------------------------------------- projects

@app.get("/api/projects")
def projects():
    out = []
    for f in sorted((library.home() / "projects").glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            d = json.loads(f.read_text())
        except Exception:
            continue
        r = library.home() / "renders" / f"{f.stem}.mp4"
        out.append({"id": f.stem, "name": d.get("name"), "template": d.get("template"), "preset": d.get("preset"),
                    "clips": len(d.get("clips", [])), "updated": f.stat().st_mtime,
                    "render": str(r) if r.exists() else None})
    return out


@app.post("/api/projects")
async def create(req: Request):
    body = await req.json()
    template = body.get("template", "ranking")
    p = Project(name=body.get("name") or ("New ranking" if template == "ranking" else "New compilation"),
                template=template, preset=body.get("preset") or ("blur" if template == "ranking" else "native"),
                title=body.get("title", ""), watermark=body.get("watermark", ""),
                max_seconds=body.get("max_seconds", 59 if template == "ranking" else 58),
                canvas=body.get("canvas", "9:16"))
    pid = new_id(p.name)
    p.id = pid
    p.save(_proj_path(pid))
    return p.to_json()


@app.get("/api/projects/{pid}")
def get_project(pid: str):
    return json.loads(_proj_path(pid).read_text())


@app.put("/api/projects/{pid}")
async def put_project(pid: str, req: Request):
    body = await req.json()
    p = Project.from_json(body)
    p.id = pid
    p.save(_proj_path(pid))
    return {"ok": True}


@app.delete("/api/projects/{pid}")
def del_project(pid: str):
    _proj_path(pid).unlink(missing_ok=True)
    return {"ok": True}


@app.post("/api/projects/{pid}/preview")
async def preview(pid: str, req: Request):
    body = await req.json()
    p = Project.from_json(body["project"]) if body.get("project") else _load(pid)
    if not p.clips:
        raise HTTPException(400, "add a clip first")
    out = library.home() / "renders" / f".preview-{pid}.png"
    try:
        with _lock:
            engine.preview(p, int(body.get("index", 0)), out, at=body.get("at"), crops=_crops)
    except Exception as e:
        raise HTTPException(500, f"{e.__class__.__name__}: {str(e)[-600:]}")
    return Response(out.read_bytes(), media_type="image/png")


@app.post("/api/projects/{pid}/render")
async def render(pid: str, req: Request):
    body = await req.json() if (await req.body()) else {}
    p = _load(pid)
    out = library.home() / "renders" / f"{pid}.mp4"

    def work(log, p, out):
        return engine.render(p, out, log=log, fast=bool(body.get("fast")))
    return {"job": _job("render", work, p, out)}


@app.get("/api/jobs/{jid}")
def job(jid: str):
    j = jobs.get(jid)
    if not j:
        raise HTTPException(404)
    return JSONResponse({k: v for k, v in j.items()}, headers={"Cache-Control": "no-store"})


@app.get("/api/renders")
def renders():
    out = []
    for f in sorted((library.home() / "renders").glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True):
        rep = engine.report_path(f)
        d = json.loads(rep.read_text()) if rep.exists() else {}
        out.append({"file": str(f), "name": (d.get("project") or {}).get("name") or f.stem,
                    "seconds": d.get("seconds"), "updated": f.stat().st_mtime,
                    "description": f.with_suffix(".txt").read_text() if f.with_suffix(".txt").exists() else ""})
    return out


def serve(host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True) -> None:
    import uvicorn
    if open_browser:
        import webbrowser
        threading.Timer(1.2, lambda: webbrowser.open(f"http://{host}:{port}")).start()
    print(f"RankVault Studio running at http://{host}:{port}  (files in {library.home()})")
    uvicorn.run(app, host=host, port=port, log_level="warning")
