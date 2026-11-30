from app import repair


def actions(text):
    return {r["action"] for r in repair.find_rules(text)}


def test_git_missing():
    assert "install_tool" in actions("'git' is not recognized as an internal or external command")
    assert "install_tool" in actions("git: command not found")


def test_cuda_fallback():
    assert "cpu_variant" in actions("CUDA error: no kernel image is available for execution on the device")


def test_port_in_use():
    assert "free_port" in actions("OSError: [Errno 10048] Only one usage of each socket address")


def test_network_retry():
    rules = repair.find_rules("Could not fetch URL https://pypi.org/simple/: Connection timed out")
    assert any(r["action"] == "retry" and r.get("retry", 0) >= 1 for r in rules)


def test_no_match():
    assert repair.find_rules("tout s'est bien passé") == []


def test_ffmpeg_missing():
    rules = repair.find_rules("'ffmpeg' is not recognized as an internal or external command")
    assert any(r["action"] == "install_tool" and r.get("tool") == "ffmpeg" for r in rules)


def test_espeak_missing():
    rules = repair.find_rules("Can't find espeak executable")
    assert any(r["action"] == "install_tool" and r.get("tool") == "espeak" for r in rules)


def test_git_pull_non_fast_forward():
    assert "git_reset_hard" in actions("fatal: Not possible to fast-forward, aborting.")


def test_python_version_incompatible():
    text = ("ERROR: Ignored the following versions that require a different python version: "
            "0.9.4 Requires-Python >=3.10,<3.13\nERROR: No matching distribution found for kokoro>=0.9.4")
    assert "python_compatible" in actions(text)


def test_package_not_found():
    rules = repair.find_rules("ERROR: No matching distribution found for espeak-ng-loader")
    assert any(r["action"] == "drop_unavailable_package" for r in rules)


def test_docker_missing():
    rules = repair.find_rules("'docker' is not recognized as an internal or external command")
    assert any(r["action"] == "install_tool" and r.get("tool") == "docker" for r in rules)
    rules = repair.find_rules("Cannot connect to the Docker daemon at unix:///var/run/docker.sock")
    assert any(r["action"] == "install_tool" and r.get("tool") == "docker" for r in rules)


def test_torch_variant_unavailable_falls_back_to_cpu():
    assert "cpu_variant" in actions("ERROR: No matching distribution found for torch==2.7.1+cu128")


def test_hf_hub_old_cli_module():
    rules = repair.find_rules(
        "Error while finding module specification for 'huggingface_hub.commands.huggingface_cli' "
        "(ModuleNotFoundError: No module named 'huggingface_hub.commands')"
    )
    assert any(r["action"] == "pip_upgrade_package" and r.get("package") == "huggingface_hub" for r in rules)
