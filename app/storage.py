import json
import os
import time
from pathlib import Path

from app.config import home_dir


def _state_path() -> Path:
    return home_dir() / "state.json"


def load_state() -> dict:
    p = _state_path()
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("installed", {})
                data.setdefault("settings", {})
                return data
        except Exception:
            pass
    return {"installed": {}, "settings": {}}


def save_state(state: dict) -> None:
    p = _state_path()
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, p)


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
