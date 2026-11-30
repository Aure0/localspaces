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


def test_pip_install_applies_first_variant_by_default(monkeypatch):
    recorded = []

    async def fake_stream(cmd, **kwargs):
        recorded.append(list(cmd))
        return []

    monkeypatch.setattr("app.steps.stream_cmd", fake_stream)

    async def go():
        step = {
            "type": "pip_install",
            "packages": ["torch"],
            "variants": [
                {"name": "cuda", "extra_index_url": "https://download.pytorch.org/whl/cu124"},
                {"name": "cpu", "extra_index_url": "https://download.pytorch.org/whl/cpu"},
            ],
        }
        await run_step(step, {"_venv": None}, {}, "src", _NullBus())
        return step

    step = asyncio.run(go())
    assert step["extra_index_url"] == "https://download.pytorch.org/whl/cu124"
    assert "--extra-index-url" in recorded[0]
    assert "https://download.pytorch.org/whl/cu124" in recorded[0]


def test_pip_install_keeps_explicit_fields_over_variant(monkeypatch):
    async def fake_stream(cmd, **kwargs):
        return []

    monkeypatch.setattr("app.steps.stream_cmd", fake_stream)

    async def go():
        step = {
            "type": "pip_install",
            "packages": ["torch"],
            "extra_index_url": "https://example.invalid/whl",
            "variants": [{"name": "cuda", "extra_index_url": "https://download.pytorch.org/whl/cu124"}],
        }
        await run_step(step, {"_venv": None}, {}, "src", _NullBus())
        return step

    step = asyncio.run(go())
    assert step["extra_index_url"] == "https://example.invalid/whl"


def test_pip_install_variant_requirements(monkeypatch):
    recorded = []

    async def fake_stream(cmd, **kwargs):
        recorded.append(list(cmd))
        return []

    monkeypatch.setattr("app.steps.stream_cmd", fake_stream)

    async def go():
        step = {
            "type": "pip_install",
            "variants": [
                {"name": "cuda", "requirements": "/src/requirments_cu128_py312.txt"},
                {"name": "cpu", "requirements": "/src/requirments_cpu_py312.txt"},
            ],
        }
        await run_step(step, {"_venv": None}, {}, "src", _NullBus())
        return step

    step = asyncio.run(go())
    assert step["requirements"] == "/src/requirments_cu128_py312.txt"
    assert "-r" in recorded[0] and "/src/requirments_cu128_py312.txt" in recorded[0]


def test_write_file_content_and_if_missing(tmp_path):
    async def go():
        target = str(tmp_path / "sub" / "f.yml")
        await run_step({"type": "write_file", "path": target, "content": "a: 1\n"}, {}, {}, "src", _NullBus())
        await run_step({"type": "write_file", "path": target, "content": "b: 2\n", "if_missing": True}, {}, {}, "src", _NullBus())

    asyncio.run(go())
    assert (tmp_path / "sub" / "f.yml").read_text(encoding="utf-8") == "a: 1\n"


def test_write_file_copy_from(tmp_path):
    src = tmp_path / "src.env"
    src.write_text("X=1\n", encoding="utf-8")

    async def go():
        await run_step(
            {"type": "write_file", "path": str(tmp_path / "dst.env"), "from": str(src), "if_missing": True},
            {}, {}, "src", _NullBus(),
        )

    asyncio.run(go())
    assert (tmp_path / "dst.env").read_text(encoding="utf-8") == "X=1\n"


def test_hf_download_uses_snapshot_download_api(monkeypatch):
    recorded = []

    async def fake_stream(cmd, **kwargs):
        recorded.append((list(cmd), kwargs.get("env")))
        return []

    monkeypatch.setattr("app.steps.stream_cmd", fake_stream)

    async def go():
        await run_step(
            {
                "type": "hf_download",
                "repo_id": "hexgrad/Kokoro-82M",
                "dest": "/tmp/models/kokoro",
                "include": ["*.pth", "voices/*"],
                "exclude": ["*.md"],
            },
            {"_venv": None}, {}, "src", _NullBus(),
        )

    asyncio.run(go())
    assert len(recorded) == 2
    pip_cmd, _ = recorded[0]
    assert "huggingface_hub" in pip_cmd and "-U" in pip_cmd
    cmd, env = recorded[1]
    assert cmd[1] == "-c" and "snapshot_download" in cmd[2]
    assert "huggingface_hub.commands" not in " ".join(cmd)
    import json as _json
    params = _json.loads(cmd[3])
    assert params["repo_id"] == "hexgrad/Kokoro-82M"
    assert params["local_dir"] == "/tmp/models/kokoro"
    assert params["allow_patterns"] == ["*.pth", "voices/*"]
    assert params["ignore_patterns"] == ["*.md"]
