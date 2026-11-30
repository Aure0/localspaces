from app.catalog import audit_catalog, audit_projects, load_catalog


def test_audit_current_catalog_is_clean():
    issues = audit_catalog()
    assert issues == [], issues


def test_all_python_projects_declare_python_requires():
    for p in load_catalog():
        steps = p["install"]["steps"] + p.get("post_install", [])
        has_py = any(s.get("type") in ("venv", "pip_install", "script") for s in steps)
        if has_py:
            assert p.get("python_requires"), f"{p['id']} manque python_requires"


def test_audit_detects_problems():
    bad = [{
        "id": "bad-proj",
        "name": "Bad",
        "category": "Test",
        "description": "d",
        "icon": "🧪",
        "python_requires": "nimporte quoi",
        "min_ram_gb": -5,
        "install": {"steps": [
            {"type": "etape-inconnue", "platform": "amiga", "cmd": ["x", "{variable_inconnue}"]},
            {"type": "venv", "path": "/tmp/x/venv"},
        ]},
        "run": {"cmd": ["x"], "port": 8188, "url": "http://127.0.0.1:9999", "healthcheck": {"url": "http://127.0.0.1:1"}},
    }]
    issues = audit_projects(bad)
    text = "\n".join(issues)
    assert "type d'étape inconnu" in text
    assert "plateforme inconnue" in text
    assert "variable inconnue" in text
    assert "python_requires invalide" in text
    assert "min_ram_gb" in text
    assert "run.url" in text
    assert "healthcheck" in text


def test_audit_detects_suspicious_package_name():
    proj = {
        "id": "p", "name": "p", "category": "T", "description": "d", "icon": "🧪", "python_requires": ">=3.10",
        "install": {"steps": [{"type": "pip_install", "packages": ["bad pkg name", "soundfile>=0.12", "espeakng-loader", "TTS>=0.22.0"]}]},
        "run": {"cmd": ["x"], "port": 8123, "url": "http://127.0.0.1:8123"},
    }
    issues = audit_projects([proj])
    text = "\n".join(issues)
    assert text.count("nom de package pip suspect") == 1
    assert "bad pkg name" in text
    assert "espeakng-loader" not in text
    assert "TTS" not in text


def test_audit_detects_port_collision():
    def mk(pid, port):
        return {
            "id": pid, "name": pid, "category": "T", "description": "d", "icon": "🧪",
            "install": {"steps": [{"type": "command", "cmd": ["x"]}]},
            "run": {"cmd": ["x"], "port": port, "url": f"http://127.0.0.1:{port}"},
        }
    issues = audit_projects([mk("a", 8000), mk("b", 8000)])
    assert any("port 8000 partagé" in i for i in issues)
