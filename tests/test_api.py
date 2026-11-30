import asyncio
import socket
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import steps as steps_mod
from app import storage
from app.installer import JobManager
from app.main import app, bus
from app.runner import Runner


def test_health():
    with TestClient(app) as client:
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"


def test_system_endpoint():
    with TestClient(app) as client:
        r = client.get("/api/system")
        assert r.status_code == 200
        data = r.json()
        assert "os" in data and "ram" in data and "gpus" in data


def test_catalog_endpoint():
    with TestClient(app) as client:
        r = client.get("/api/catalog")
        assert r.status_code == 200
        data = r.json()
        assert len(data["projects"]) == 10
        assert len(data["categories"]) >= 5
        for p in data["projects"]:
            assert "status" in p and "installed" in p["status"]


def test_index_served():
    with TestClient(app) as client:
        r = client.get("/")
        assert r.status_code == 200
        assert "LocalSpaces" in r.text


def _fake_project(steps):
    return {
        "id": "fake",
        "name": "Fake",
        "install": {"steps": steps},
        "run": {"cmd": ["echo", "x"], "port": 9, "url": "http://127.0.0.1:9"},
        "_venv": None,
    }


def test_install_success():
    jm = JobManager(bus, {"gpus": {"cuda_available": False}})
    job = jm.create_job("fake")
    project = _fake_project([{"type": "command", "cmd": [sys.executable, "-c", "print('hello')"]}])
    job = asyncio.run(jm.run_install(project, job))
    assert job["status"] == "success"
    assert job["steps"][0]["status"] == "success"
    assert storage.is_installed("fake")


def test_install_optional_failure_is_skipped():
    jm = JobManager(bus, {})
    job = jm.create_job("fake")
    project = _fake_project([
        {"type": "command", "cmd": [sys.executable, "-c", "import sys; sys.exit(3)"], "optional": True},
    ])
    job = asyncio.run(jm.run_install(project, job))
    assert job["status"] == "success"
    assert job["steps"][0]["status"] == "skipped"


def test_install_hard_failure():
    jm = JobManager(bus, {})
    job = jm.create_job("fake")
    project = _fake_project([
        {"type": "command", "cmd": [sys.executable, "-c", "import sys; sys.exit(3)"]},
    ])
    job = asyncio.run(jm.run_install(project, job))
    assert job["status"] == "failed"
    assert job["error"]


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def test_runner_start_healthcheck_stop():
    runner = Runner(bus)
    port = _free_port()
    project = {
        "id": "webtest",
        "name": "WebTest",
        "run": {
            "cmd": [sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"],
            "port": port,
            "url": f"http://127.0.0.1:{port}",
            "healthcheck": {"url": f"http://127.0.0.1:{port}", "timeout_s": 30},
        },
    }

    async def scenario():
        status = await runner.start(project)
        assert status["running"] is True
        for _ in range(60):
            if runner.status("webtest")["status"] == "running":
                break
            await asyncio.sleep(0.5)
        assert runner.status("webtest")["status"] == "running"
        assert runner.status("webtest")["url"] == f"http://127.0.0.1:{port}"
        await runner.stop("webtest")
        await asyncio.sleep(0.5)
        assert runner.status("webtest")["running"] is False

    asyncio.run(scenario())


def test_start_requires_install():
    with TestClient(app) as client:
        r = client.post("/api/projects/comfyui/start")
        assert r.status_code == 409


def test_unknown_project_404():
    with TestClient(app) as client:
        assert client.get("/api/projects/inconnu").status_code == 404
        assert client.post("/api/projects/inconnu/install").status_code == 404


def test_system_refresh():
    with TestClient(app) as client:
        r = client.get("/api/system?refresh=true")
        assert r.status_code == 200
        assert "detected_at" in r.json()


def test_project_logs_endpoint():
    with TestClient(app) as client:
        bus.publish("project:ollama", "info", "ligne de test")
        r = client.get("/api/projects/ollama/logs?limit=10")
        assert r.status_code == 200
        messages = [rec["message"] for rec in r.json()["logs"]]
        assert "ligne de test" in messages


def test_sse_stream_backlog():
    with TestClient(app) as client:
        bus.publish("app", "info", "ligne-test-sse")
        with client.stream("GET", "/api/logs/stream?source=app&tail=1000") as r:
            assert r.status_code == 200
            assert r.headers["content-type"].startswith("text/event-stream")
            got = []
            for line in r.iter_lines():
                if line.startswith("data: "):
                    got.append(line)
                    if any("ligne-test-sse" in g for g in got):
                        break
                    if len(got) >= 200:
                        break
            assert any("ligne-test-sse" in g for g in got)


def test_runner_bad_command_raises_clean_error():
    runner = Runner(bus)
    project = {
        "id": "badcmd",
        "name": "BadCmd",
        "run": {"cmd": ["commande-inexistante-xyz123"], "port": None, "url": None},
    }

    async def go():
        with pytest.raises(RuntimeError, match="Commande introuvable"):
            await runner.start(project)

    asyncio.run(go())
    assert "badcmd" not in runner.procs


def test_install_venv_then_command_uses_venv_python(tmp_path):
    venv_path = str(tmp_path / "venv")
    jm = JobManager(bus, {})
    project = {
        "id": "vtest",
        "name": "VTest",
        "_venv": venv_path,
        "install": {"steps": [{"type": "venv", "path": venv_path}]},
        "run": {"cmd": ["echo", "x"]},
    }
    job = asyncio.run(jm.run_install(project, job := jm.create_job("vtest")))
    assert job["status"] == "success", job["error"]
    py = steps_mod.python_for_venv(venv_path)
    rel = ("Scripts", "python.exe") if sys.platform == "win32" else ("bin", "python")
    assert py == str(Path(venv_path).joinpath(*rel))
    project["install"]["steps"].append({
        "type": "command",
        "cmd": [py, "-c", "import sys; print('VENVOK', sys.prefix)"],
        "timeout": 60,
    })
    job2 = asyncio.run(jm.run_install(project, jm.create_job("vtest")))
    assert job2["status"] == "success", job2["error"]
    hist = bus.history("install:vtest", 200)
    assert any("VENVOK" in r["message"] and venv_path in r["message"] for r in hist)


def test_internal_error_in_step_fails_job_cleanly(monkeypatch):
    async def boom(*args, **kwargs):
        raise ValueError("bug interne simulé")

    monkeypatch.setattr(steps_mod, "run_step", boom)
    jm = JobManager(bus, {})
    project = {
        "id": "errtest",
        "name": "ErrTest",
        "_venv": None,
        "install": {"steps": [{"type": "command", "cmd": ["x"]}]},
        "run": {"cmd": ["x"]},
    }
    job = asyncio.run(jm.run_install(project, jm.create_job("errtest")))
    assert job["status"] == "failed"
    assert "bug interne simulé" in (job["error"] or "")


def test_update_requires_install():
    with TestClient(app) as client:
        assert client.post("/api/projects/comfyui/update").status_code == 409


def test_update_check_without_git_clone():
    with TestClient(app) as client:
        r = client.get("/api/projects/ollama/update/check")
        assert r.status_code == 200
        assert r.json()["update_available"] is None


def test_run_update_uses_derived_steps_with_upgrade(monkeypatch, tmp_path):
    recorded = []

    async def fake_stream(cmd, **kwargs):
        recorded.append(list(cmd) if isinstance(cmd, list) else cmd)
        return []

    monkeypatch.setattr(steps_mod, "stream_cmd", fake_stream)
    storage.mark_installed("upd")
    jm = JobManager(bus, {})
    venv = str(tmp_path / "venv")
    project = {
        "id": "upd",
        "name": "Upd",
        "_venv": venv,
        "install": {"steps": [
            {"type": "venv", "path": venv},
            {"type": "pip_install", "venv": venv, "packages": ["demo-pkg"]},
        ]},
        "run": {"cmd": ["echo", "x"]},
    }
    job = asyncio.run(jm.run_update(project, jm.create_job("upd", kind="update")))
    assert job["status"] == "success", job["error"]
    pip_cmds = [c for c in recorded if isinstance(c, list) and "pip" in c]
    assert pip_cmds and "-U" in pip_cmds[0]
    assert not any(isinstance(c, list) and "venv" in c for c in recorded)
    hist = bus.history("update:upd", 200)
    assert any("Mise à jour" in r["message"] for r in hist)
    project_logs = bus.history("project:upd", 200)
    assert any(r["source"] == "update:upd" for r in project_logs)


def test_settings_endpoints():
    with TestClient(app) as client:
        r = client.get("/api/settings")
        assert r.status_code == 200
        data = r.json()
        assert "schema" in data and "values" in data
        assert data["values"]["theme"] == "dark"
        r = client.put("/api/settings", json={"theme": "light", "force_cpu": True})
        assert r.status_code == 200
        assert r.json()["values"]["theme"] == "light"
        assert client.get("/api/settings").json()["values"]["force_cpu"] is True
        assert client.put("/api/settings", json={"theme": "neon"}).status_code == 400
        assert client.put("/api/settings", json={"inconnu": 1}).status_code == 400


def test_admin_reset_scopes():
    with TestClient(app) as client:
        assert client.post("/api/admin/reset", json={"scope": "settings"}).status_code == 200
        assert client.post("/api/admin/reset", json={"scope": "logs"}).status_code == 200
        assert client.post("/api/admin/reset", json={"scope": "nimportequoi"}).status_code == 400


def test_drop_unavailable_package_repair(monkeypatch):
    calls = []

    async def fake_stream(cmd, **kwargs):
        argv = list(cmd) if isinstance(cmd, list) else cmd
        calls.append(argv)
        joined = " ".join(map(str, argv))
        if "bad-pkg-xyz" in joined:
            raise steps_mod.StepError(
                "Commande échouée (code 1) : pip install …",
                "ERROR: Could not find a version that satisfies the requirement bad-pkg-xyz (from versions: none)\n"
                "ERROR: No matching distribution found for bad-pkg-xyz",
            )
        return []

    monkeypatch.setattr(steps_mod, "stream_cmd", fake_stream)
    jm = JobManager(bus, {})
    project = {
        "id": "drop", "name": "Drop", "_venv": None, "python_requires": ">=3.10",
        "install": {"steps": [{"type": "pip_install", "packages": ["bad-pkg-xyz", "soundfile"]}]},
        "run": {"cmd": ["x"]},
    }
    job = asyncio.run(jm.run_install(project, jm.create_job("drop")))
    assert job["status"] == "success", job["error"]
    pip_calls = [" ".join(map(str, c)) for c in calls if isinstance(c, list) and "pip" in c]
    assert pip_calls and "soundfile" in pip_calls[-1] and "bad-pkg-xyz" not in pip_calls[-1]


def test_python_compatible_rule_is_noop_when_venv_python_ok():
    jm = JobManager(bus, {})
    rule = {"name": "pip-python-incompatible", "pattern": r"No matching distribution found", "action": "python_compatible"}
    step = {"type": "pip_install", "venv": None}
    project = {"python_requires": ">=3.10", "_venv": None}
    ok = asyncio.run(jm._apply_rule(rule, step, project, "install:t", "No matching distribution found for x"))
    assert ok is False
