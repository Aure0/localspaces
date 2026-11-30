import asyncio
import json
import logging
import shutil
import subprocess
import webbrowser
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles

from app import catalog as catalog_mod
from app import settings as settings_mod
from app import storage
from app import system as system_mod
from app.config import APP_NAME, VERSION, home_dir, projects_dir
from app.installer import JobManager
from app.logs import BusLogHandler, LogBus
from app.runner import Runner

LOG_LEVELS = {"debug": 0, "info": 1, "success": 1, "warn": 2, "warning": 2, "error": 3}

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

bus = LogBus()
runner = Runner(bus)


@asynccontextmanager
async def lifespan(app: FastAPI):
    home = home_dir()
    (home / "logs").mkdir(parents=True, exist_ok=True)
    conf = settings_mod.get_settings()
    handlers = [logging.StreamHandler(), BusLogHandler(bus, "app")]
    if conf.get("log_to_file", True):
        handlers.insert(0, logging.FileHandler(home / "logs" / "app.log", encoding="utf-8"))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=handlers)
    app.state.bus = bus
    app.state.runner = runner
    app.state.jobs = JobManager(bus, system_mod.detect_cached())
    app.state.catalog = catalog_mod.load_catalog()
    bus.set_loop(asyncio.get_running_loop())
    bus.maxlen = int(conf.get("log_history_lines", 2000))
    bus.buffers = {k: deque(v, maxlen=bus.maxlen) for k, v in bus.buffers.items()}
    bus.publish("app", "info", f"{APP_NAME} v{VERSION} démarré — données: {home} — {len(app.state.catalog)} projets dans le catalogue.")
    for pid in conf.get("auto_start_projects", []):
        if storage.is_installed(pid):
            try:
                await runner.start(catalog_mod.load_project(pid))
            except Exception as exc:
                bus.publish("app", "error", f"Auto-démarrage de '{pid}' impossible: {exc}")
    yield
    if settings_mod.get_settings().get("close_projects_on_exit", True):
        await runner.stop_all()
    bus.publish("app", "info", f"{APP_NAME} arrêté.")


app = FastAPI(title=APP_NAME, version=VERSION, lifespan=lifespan)


def _find_project(project_id: str) -> dict | None:
    for p in app.state.catalog:
        if p["id"] == project_id:
            return p
    return None


def _statuses() -> dict:
    out = {}
    for p in app.state.catalog:
        pid = p["id"]
        out[pid] = {"installed": storage.is_installed(pid), **runner.status(pid)}
    return out


def _public_project(p: dict, statuses: dict) -> dict:
    keys = ("id", "name", "category", "description", "icon", "tags", "upstream", "docs",
            "python_requires", "min_ram_gb", "min_disk_gb", "gpu_recommended", "depends_on")
    q = {k: p[k] for k in keys if k in p}
    q["status"] = statuses.get(p["id"], {"installed": False, "running": False, "status": "stopped"})
    return q


@app.get("/api/health")
def health():
    return {"status": "ok", "app": APP_NAME, "version": VERSION}


@app.get("/api/system")
def get_system(refresh: bool = False):
    max_age = int(settings_mod.get_settings().get("system_refresh_seconds", 60))
    if refresh:
        return system_mod.detect()
    return system_mod.detect_cached(max_age=max_age)


@app.get("/api/settings")
def get_settings():
    return {"schema": settings_mod.SCHEMA, "values": settings_mod.get_settings()}


@app.put("/api/settings")
async def put_settings(patch: dict):
    try:
        values = settings_mod.update_settings(patch)
    except KeyError as exc:
        raise HTTPException(400, str(exc))
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    bus.publish("app", "info", "Réglages mis à jour.")
    return {"values": values}


@app.post("/api/admin/reset")
async def admin_reset(body: dict):
    scope = body.get("scope")
    if scope == "settings":
        settings_mod.reset_settings()
        bus.publish("app", "info", "Réglages réinitialisés.")
        return {"reset": "settings"}
    if scope == "logs":
        bus.buffers.clear()
        log_file = home_dir() / "logs" / "app.log"
        if log_file.exists():
            log_file.write_text("", encoding="utf-8")
        bus.publish("app", "info", "Logs vidés.")
        return {"reset": "logs"}
    if scope == "projects":
        for p in app.state.catalog:
            await runner.stop(p["id"])
            shutil.rmtree(projects_dir() / p["id"], ignore_errors=True)
        state = storage.load_state()
        state["installed"] = {}
        storage.save_state(state)
        bus.publish("app", "warn", "Tous les projets ont été désinstallés.")
        return {"reset": "projects"}
    raise HTTPException(400, f"scope inconnu: {scope!r} (attendu: projects|logs|settings)")


@app.get("/api/catalog")
def get_catalog():
    statuses = _statuses()
    projects = [_public_project(p, statuses) for p in app.state.catalog]
    categories: dict[str, list[str]] = {}
    for item in projects:
        categories.setdefault(item["category"], []).append(item["id"])
    return {
        "projects": projects,
        "categories": [
            {"name": name, "project_ids": ids}
            for name, ids in sorted(categories.items())
        ],
    }


@app.get("/api/projects/{project_id}")
def get_project(project_id: str):
    p = _find_project(project_id)
    if not p:
        raise HTTPException(404, f"Projet inconnu: {project_id}")
    resolved = catalog_mod.load_project(project_id)
    statuses = _statuses()
    out = _public_project(p, statuses)
    out["install"] = resolved["install"]
    out["run"] = {k: v for k, v in resolved["run"].items() if k != "env"}
    return out


@app.post("/api/projects/{project_id}/install")
async def install_project(project_id: str):
    p = _find_project(project_id)
    if not p:
        raise HTTPException(404, f"Projet inconnu: {project_id}")
    if storage.is_installed(project_id):
        return {"job_id": None, "already_installed": True}
    existing = app.state.jobs.active_job_for(project_id)
    if existing:
        return {"job_id": existing["id"], "already_running": True}
    resolved = catalog_mod.load_project(project_id)
    job = app.state.jobs.create_job(project_id)
    asyncio.create_task(app.state.jobs.run_install(resolved, job))
    return {"job_id": job["id"]}


@app.post("/api/projects/{project_id}/start")
async def start_project(project_id: str):
    resolved = catalog_mod.load_project(project_id)
    if not resolved:
        raise HTTPException(404, f"Projet inconnu: {project_id}")
    if not storage.is_installed(project_id):
        raise HTTPException(409, "Installez d'abord le projet.")
    try:
        status = await runner.start(resolved)
    except Exception as exc:
        raise HTTPException(500, str(exc))
    if status.get("running") and status.get("url") and settings_mod.get_settings().get("open_on_start"):
        try:
            webbrowser.open(status["url"])
        except Exception:
            pass
    return status


@app.post("/api/projects/{project_id}/stop")
async def stop_project(project_id: str):
    stopped = await runner.stop(project_id)
    return {"stopped": stopped, **runner.status(project_id)}


@app.post("/api/projects/{project_id}/update")
async def update_project(project_id: str):
    resolved = catalog_mod.load_project(project_id)
    if not resolved:
        raise HTTPException(404, f"Projet inconnu: {project_id}")
    if not storage.is_installed(project_id):
        raise HTTPException(409, "Installez d'abord le projet.")
    existing = app.state.jobs.active_job_for(project_id)
    if existing:
        return {"job_id": existing["id"], "already_running": True}
    was_running = runner.status(project_id)["running"]
    if was_running:
        await runner.stop(project_id)
        bus.publish("app", "info", f"{resolved['name']} arrêté pour la mise à jour.")
    job = app.state.jobs.create_job(project_id, kind="update")

    async def _do_update():
        await app.state.jobs.run_update(resolved, job)
        if was_running and job["status"] == "success":
            try:
                await runner.start(resolved)
                bus.publish("app", "info", f"{resolved['name']} redémarré après mise à jour.")
            except Exception as exc:
                bus.publish("app", "error", f"Redémarrage après mise à jour impossible: {exc}")

    asyncio.create_task(_do_update())
    return {"job_id": job["id"], "was_running": was_running}


@app.get("/api/projects/{project_id}/update/check")
async def update_check(project_id: str):
    resolved = catalog_mod.load_project(project_id)
    if not resolved:
        raise HTTPException(404, f"Projet inconnu: {project_id}")
    clone = next((s for s in resolved["install"]["steps"] if s.get("type") == "git_clone"), None)
    if not clone:
        return {"update_available": None, "reason": "pas de dépôt git cloné (projet binaire)"}
    dest, url = clone["dest"], clone["url"]
    if not (Path(dest) / ".git").exists():
        return {"update_available": None, "reason": "sources non clonées (installez d'abord)"}

    def _check():
        local = subprocess.run(["git", "-C", dest, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=30)
        remote = subprocess.run(["git", "ls-remote", url, "HEAD"], capture_output=True, text=True, timeout=60)
        if local.returncode != 0 or remote.returncode != 0:
            raise RuntimeError("git indisponible ou dépôt injoignable")
        return local.stdout.strip(), remote.stdout.split()[0]

    try:
        local, remote = await asyncio.to_thread(_check)
    except Exception as exc:
        return {"update_available": None, "reason": str(exc)}
    return {"update_available": local != remote, "local": local[:12], "remote": remote[:12]}


@app.delete("/api/projects/{project_id}")
async def uninstall_project(project_id: str):
    if not _find_project(project_id):
        raise HTTPException(404, f"Projet inconnu: {project_id}")
    await runner.stop(project_id)
    shutil.rmtree(projects_dir() / project_id, ignore_errors=True)
    storage.mark_uninstalled(project_id)
    bus.publish("app", "info", f"Projet '{project_id}' désinstallé.")
    return {"uninstalled": True}


@app.get("/api/projects/{project_id}/logs")
def project_logs(project_id: str, limit: int = 500, source: str = "all"):
    if source == "all":
        src = f"project:{project_id}"
    else:
        src = source
    return {"logs": bus.history(src, limit)}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    job = app.state.jobs.get_job(job_id)
    if not job:
        raise HTTPException(404, f"Job inconnu: {job_id}")
    return job


@app.get("/api/logs/stream")
async def logs_stream(request: Request, source: str = "all", tail: int = 200):
    min_level = LOG_LEVELS.get(settings_mod.get_settings().get("log_min_level", "info"), 1)

    def visible(rec):
        return LOG_LEVELS.get(rec.get("level"), 1) >= min_level

    async def gen():
        for rec in bus.history(source, tail):
            if visible(rec):
                yield f"data: {json.dumps(rec, ensure_ascii=False)}\n\n"
        q = bus.subscribe()
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    rec = await asyncio.wait_for(q.get(), timeout=15)
                    if visible(rec):
                        yield f"data: {json.dumps(rec, ensure_ascii=False)}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        finally:
            bus.unsubscribe(q)

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
