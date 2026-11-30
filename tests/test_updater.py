from app.catalog import load_project
from app.updater import derive_update_steps


def _fake_project():
    return {
        "id": "demo",
        "install": {"steps": [
            {"id": "clone", "type": "git_clone", "url": "https://example.com/x.git", "dest": "/tmp/x/src"},
            {"id": "venv", "type": "venv", "path": "/tmp/x/venv"},
            {"id": "deps", "type": "pip_install", "venv": "/tmp/x/venv", "packages": ["pkg"]},
            {"id": "model", "type": "hf_download", "repo_id": "a/b", "dest": "/tmp/x/models"},
            {"id": "tool", "type": "winget", "package_id": "Git.Git", "platform": "windows"},
            {"id": "run-cmd", "type": "command", "cmd": ["echo", "hi"]},
        ]},
        "post_install": [],
        "run": {"cmd": ["x"]},
    }


def test_derive_maps_git_clone_to_pull():
    steps = derive_update_steps(_fake_project())
    git = next(s for s in steps if s["type"] == "command" and "pull" in s.get("cmd", []))
    assert git["cmd"][:3] == ["git", "-C", "/tmp/x/src"]
    assert git.get("optional") is True


def test_derive_pip_gets_upgrade_flag():
    steps = derive_update_steps(_fake_project())
    pip = next(s for s in steps if s["type"] == "pip_install")
    assert pip["upgrade"] is True
    assert pip["id"] == "maj-deps"


def test_derive_keeps_model_downloads():
    steps = derive_update_steps(_fake_project())
    assert any(s["type"] == "hf_download" for s in steps)


def test_derive_winget_becomes_upgrade_command():
    steps = derive_update_steps(_fake_project())
    w = next(s for s in steps if "winget" in str(s.get("cmd", [])))
    assert "upgrade" in w["cmd"]
    assert w.get("platform") == "windows"


def test_derive_skips_venv_and_plain_commands():
    steps = derive_update_steps(_fake_project())
    assert not any(s["type"] == "venv" for s in steps)
    assert not any(s.get("id") == "run-cmd" for s in steps)


def test_derive_explicit_update_override():
    p = _fake_project()
    p["update"] = {"steps": [{"id": "custom", "type": "command", "cmd": ["echo", "maj"]}]}
    assert [s["id"] for s in derive_update_steps(p)] == ["custom"]


def test_derive_from_real_catalog_comfyui():
    p = load_project("comfyui")
    steps = derive_update_steps(p)
    assert any(s["type"] == "command" and "pull" in s.get("cmd", []) for s in steps)
    assert any(s["type"] == "pip_install" and s.get("upgrade") for s in steps)
