import json

from app import storage
from app.config import home_dir


def test_mark_and_check_installed():
    assert storage.is_installed("demo") is False
    storage.mark_installed("demo")
    assert storage.is_installed("demo") is True
    storage.mark_uninstalled("demo")
    assert storage.is_installed("demo") is False


def test_state_persisted_on_disk():
    storage.mark_installed("demo2")
    raw = json.loads((home_dir() / "state.json").read_text(encoding="utf-8"))
    assert "demo2" in raw["installed"]
