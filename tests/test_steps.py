import asyncio
import sys

import pytest

from app.steps import StepError, python_for_venv, run_step, stream_cmd


class _NullBus:
    def publish(self, *args, **kwargs):
        pass


def test_python_for_venv_posix(tmp_path):
    venv = tmp_path / "venv"
    py = venv / "bin" / "python"
    py.parent.mkdir(parents=True)
    py.touch()
    assert python_for_venv(str(venv), platform_name="posix") == str(py)
    assert python_for_venv(str(tmp_path / "inexistant"), platform_name="posix") == sys.executable
    assert python_for_venv(None) == sys.executable


def test_python_for_venv_windows(tmp_path):
    venv = tmp_path / "venv"
    py = venv / "Scripts" / "python.exe"
    py.parent.mkdir(parents=True)
    py.touch()
    assert python_for_venv(str(venv), platform_name="nt") == str(py)


def test_stream_cmd_success_streams_lines():
    async def go():
        lines = []
        out = await stream_cmd([sys.executable, "-c", "print('a'); print('b')"], log=lines.append)
        assert out == ["a", "b"]
        assert lines == ["a", "b"]

    asyncio.run(go())


def test_stream_cmd_string_is_split_not_unpacked():
    async def go():
        out = await stream_cmd("echo bonjour", timeout=30)
        assert out == ["bonjour"]

    asyncio.run(go())


def test_stream_cmd_failure_raises_with_output():
    async def go():
        with pytest.raises(StepError) as err:
            await stream_cmd([sys.executable, "-c", "import sys; print('partial'); sys.exit(7)"], timeout=30)
        assert "code 7" in str(err.value)
        assert "partial" in err.value.output

    asyncio.run(go())


def test_stream_cmd_timeout_kills_process():
    async def go():
        with pytest.raises(StepError) as err:
            await stream_cmd(
                [sys.executable, "-c", "import time; print('start', flush=True); time.sleep(60)"],
                timeout=2,
            )
        assert "Délai dépassé" in str(err.value)

    asyncio.run(go())


def test_winget_already_installed_is_tolerated(monkeypatch):
    async def fake_stream(cmd, **kwargs):
        raise StepError(
            "Commande échouée (code 2316632107) : winget install …",
            "Un package existant a déjà été installé. Tentative de mise à niveau du package installé...\n"
            "Aucune version de package plus récente n'est disponible à partir des sources configurées.",
        )

    monkeypatch.setattr("app.steps.stream_cmd", fake_stream)

    async def go():
        await run_step({"type": "winget", "package_id": "eSpeak-NG.eSpeak-NG"}, {"_venv": None}, {}, "src", _NullBus())

    asyncio.run(go())


def test_pip_install_upgrade_flag_adds_U(monkeypatch):
    recorded = []

    async def fake_stream(cmd, **kwargs):
        recorded.append(list(cmd))
        return []

    monkeypatch.setattr("app.steps.stream_cmd", fake_stream)

    async def go():
        await run_step(
            {"type": "pip_install", "packages": ["demo-pkg"], "upgrade": True},
            {"_venv": None}, {}, "src", _NullBus(),
        )

    asyncio.run(go())
    assert recorded and "-U" in recorded[0]
