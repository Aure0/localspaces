import asyncio
import socket
import sys

from fastapi.testclient import TestClient

from app import storage
from app.installer import JobManager
from app.logs import LogBus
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
