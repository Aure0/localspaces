import json
import os
import time
from pathlib import Path

from app.config import home_dir

_CACHE: dict[str, tuple] = {}


def _state_path() -> Path:
    return home_dir() / "state.json"


def load_state() -> dict:
    p = _state_path()
    try:
        mtime = p.stat().st_mtime
    except OSError:
        mtime = None
    key = str(p)
    cached = _CACHE.get(key)
    if cached is not None and cached[0] == mtime:
        return cached[1]
    data = {"installed": {}, "settings": {}}
    if p.exists():
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                data = raw
                data.setdefault("installed", {})
                data.setdefault("settings", {})
        except Exception:
            pass
    _CACHE[key] = (mtime, data)
    return data


def save_state(state: dict) -> None:
    p = _state_path()
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, p)
    try:
        mtime = p.stat().st_mtime
    except OSError:
        mtime = None
    _CACHE[str(p)] = (mtime, state)


def mark_installed(project_id: str) -> None:
    state = load_state()
    state["installed"][project_id] = {"installed_at": time.time()}
    save_state(state)


def mark_uninstalled(project_id: str) -> None:
    state = load_state()
    state["installed"].pop(project_id, None)
    save_state(state)


def is_installed(project_id: str) -> bool:
    return project_id in load_state().get("installed", {})
