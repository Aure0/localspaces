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


KNOWN_STEP_TYPES = {"venv", "git_clone", "pip_install", "command", "powershell", "winget", "brew", "download", "hf_download", "script", "write_file"}
KNOWN_PLATFORMS = {"windows", "linux", "darwin", "any"}
KNOWN_VARS = {"home", "app_dir", "project_dir", "src", "venv", "venv_python"}
PY_STEP_TYPES = {"venv", "pip_install", "script"}


def audit_projects(projects: list[dict]) -> list[str]:
    from app import pyver

    issues: list[str] = []
    ports: dict[int, str] = {}
    for p in projects:
        pid = p.get("id", "?")
        steps = list(p.get("install", {}).get("steps", [])) + list(p.get("post_install", []))
        for st in steps:
            t = st.get("type")
            if t not in KNOWN_STEP_TYPES:
                issues.append(f"{pid}: type d'étape inconnu {t!r}")
            plat = st.get("platform")
            if plat is not None and plat not in KNOWN_PLATFORMS:
                issues.append(f"{pid}: plateforme inconnue {plat!r}")
            for var in re.findall(r"\{(\w+)\}", json.dumps(st)):
                if var not in KNOWN_VARS:
                    issues.append(f"{pid}: variable inconnue {{{var}}}")
            if t == "pip_install":
                pkg_re = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?(\[[^\]]*\])?((>=|<=|==|!=|~=|<|>)[^,;]+(,[^,;]+)*)?$")
                for pkg in st.get("packages", []):
                    if not pkg_re.match(str(pkg)):
                        issues.append(f"{pid}: nom de package pip suspect {pkg!r}")
        run = p.get("run", {})
        port = run.get("port")
        if port:
            if port in ports:
                issues.append(f"port {port} partagé par {ports[port]!r} et {pid!r}")
            ports[port] = pid
            if str(port) not in str(run.get("url", "")):
                issues.append(f"{pid}: run.port={port} mais run.url={run.get('url')!r} ne contient pas ce port")
            hc = run.get("healthcheck") or {}
            if hc.get("url") and str(port) not in hc["url"]:
                issues.append(f"{pid}: healthcheck.url={hc.get('url')!r} ne vise pas le port {port}")
        if any(st.get("type") in PY_STEP_TYPES for st in steps):
            pr = p.get("python_requires")
            if not pr:
                issues.append(f"{pid}: étapes Python présentes mais 'python_requires' manquant")
            else:
                try:
                    pyver.parse_requires(pr)
                except Exception as exc:
                    issues.append(f"{pid}: python_requires invalide {pr!r}: {exc}")
        for field in ("min_ram_gb", "min_disk_gb"):
            if field in p and (not isinstance(p[field], (int, float)) or p[field] <= 0):
                issues.append(f"{pid}: {field} doit être un nombre positif")
    return issues


def audit_catalog() -> list[str]:
    try:
        projects = load_catalog()
    except Exception as exc:
        return [f"catalogue illisible: {exc}"]
    return audit_projects(projects)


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
