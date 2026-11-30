from app import catalog


def test_catalog_has_ten_projects():
    projects = catalog.load_catalog()
    assert len(projects) == 10
    ids = [p["id"] for p in projects]
    assert len(set(ids)) == 10


def test_catalog_categories():
    projects = catalog.load_catalog()
    categories = {p["category"] for p in projects}
    assert len(categories) >= 5


def test_each_project_has_install_and_run():
    for p in catalog.load_catalog():
        assert isinstance(p["install"]["steps"], list) and p["install"]["steps"]
        assert isinstance(p["run"]["cmd"], list) and p["run"]["cmd"]
        assert p["run"]["port"] and p["run"]["url"]


def test_validate_catches_errors():
    errors = catalog.validate({"id": "Bad ID!", "name": "x"})
    assert errors
    assert catalog.validate({
        "id": "ok-id", "name": "Ok", "category": "Test", "description": "d",
        "icon": "🧪", "install": {"steps": []}, "run": {"cmd": ["x"], "port": 9999},
    }) == []


def test_load_project_resolves_variables():
    p = catalog.load_project("comfyui")
    assert p is not None
    assert "{venv_python}" not in str(p["run"]["cmd"])
    assert "{src}" not in str(p["install"]["steps"][0]["dest"])
    assert p["run"]["port"] == 8188


def test_load_unknown_project():
    assert catalog.load_project("n-existe-pas") is None
