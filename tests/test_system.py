from app import system


def test_detect_structure():
    data = system.detect()
    for key in ("os", "cpu", "ram", "gpus", "disk", "python", "tools", "admin", "platform"):
        assert key in data
    assert data["cpu"]["cores"] >= 1
    assert data["ram"]["total_gb"] and data["ram"]["total_gb"] > 0
    assert isinstance(data["gpus"]["gpus"], list)
    assert isinstance(data["gpus"]["cuda_available"], bool)
    assert data["disk"]["free_gb"] and data["disk"]["free_gb"] > 0
    assert data["python"]["version"]
    assert data["tools"]["git"]["present"] is True


def test_gb_conversion():
    assert system._gb_from_kb(1024 * 1024) == 1.0
    assert system._gb_from_kb(512 * 1024) == 0.5


def test_detect_cached():
    first = system.detect_cached()
    second = system.detect_cached()
    assert first is second
