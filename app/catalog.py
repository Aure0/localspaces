import copy
import json
import os
import re
from pathlib import Path

from app import template
from app.config import home_dir, projects_dir

CATALOG_DIR = Path(__file__).resolve().parent.parent / "catalog" / "projects"
REQUIRED_FIELDS = ["id", "name", "category", "description", "icon", "install", "run"]
ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def variables(project_id: str) -> dict:
    pdir = projects_dir() / project_id
    venv = pdir / "venv"
    if os.name == "nt":
        python = venv / "Scripts" / "python.exe"
    else:
        python = venv / "bin" / "python"
    return {
        "home": str(home_dir()),
        "app_dir": str(Path(__file__).resolve().parent.parent),
        "project_dir": str(pdir),
        "src": str(pdir / "src"),
        "venv": str(venv),
        "venv_python": str(python),
    }


def validate(project: dict) -> list[str]:
    errors = []
    for field in REQUIRED_FIELDS:
        if field not in project:
            errors.append(f"champ requis manquant: {field}")
    pid = project.get("id", "")
    if pid and not ID_PATTERN.match(str(pid)):
        errors.append(f"id invalide: {pid!r} (attendu: [a-z0-9-])")
    install = project.get("install")
    if not isinstance(install, dict) or not isinstance(install.get("steps"), list):
        errors.append("install.steps doit être une liste")
    run = project.get("run")
    if not isinstance(run, dict) or "cmd" not in run:
        errors.append("run.cmd requis")
    port = run.get("port") if isinstance(run, dict) else None
    if port is not None and not (1 <= int(port) <= 65535):
        errors.append(f"port invalide: {port}")
    return errors


_CACHE: dict = {"sig": None, "data": []}


def _catalog_signature() -> tuple:
    if not CATALOG_DIR.exists():
        return ()
    return tuple((f.name, f.stat().st_mtime) for f in sorted(CATALOG_DIR.glob("*.json")))


def load_catalog() -> list[dict]:
    sig = _catalog_signature()
    if _CACHE["sig"] == sig:
        return _CACHE["data"]
    projects = []
    for f in sorted(CATALOG_DIR.glob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        errors = validate(data)
        if errors:
            raise ValueError(f"{f.name}: {errors}")
        data["_file"] = f.name
        projects.append(data)
    ids = [p["id"] for p in projects]
    if len(ids) != len(set(ids)):
        raise ValueError(f"ids en double dans le catalogue: {ids}")
    _CACHE["sig"] = sig
    _CACHE["data"] = projects
    return projects


def load_project(project_id: str) -> dict | None:
    for p in load_catalog():
        if p["id"] == project_id:
            vars_ = variables(project_id)
            resolved = copy.deepcopy(p)
            resolved["install"] = template.resolve_deep(p["install"], vars_)
            resolved["run"] = template.resolve_deep(p["run"], vars_)
            resolved["post_install"] = template.resolve_deep(p.get("post_install", []), vars_)
            if "update" in p:
                resolved["update"] = template.resolve_deep(p["update"], vars_)
            resolved["_venv"] = vars_["venv"]
            return resolved
    return None
