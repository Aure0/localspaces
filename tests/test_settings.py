import pytest

from app import settings


def test_defaults_cover_all_schema_options():
    defaults = settings._defaults()
    keys = {opt["key"] for cat in settings.SCHEMA for opt in cat["options"]}
    assert set(defaults) == keys
    assert len(keys) >= 20


def test_schema_is_categorized():
    ids = [cat["id"] for cat in settings.SCHEMA]
    assert len(ids) == len(set(ids))
    assert {"general", "appearance", "install", "run", "logs", "advanced"} <= set(ids)


def test_get_settings_returns_defaults():
    values = settings.get_settings()
    assert values["theme"] == "dark"
    assert values["default_step_timeout"] == 1800
    assert values["auto_install_missing_tools"] is True


def test_update_settings_valid():
    values = settings.update_settings({"theme": "light", "default_step_timeout": 300, "auto_start_projects": "ollama, comfyui"})
    assert values["theme"] == "light"
    assert values["default_step_timeout"] == 300
    assert values["auto_start_projects"] == ["ollama", "comfyui"]
    assert settings.get_settings()["theme"] == "light"


def test_update_settings_rejects_bad_values():
    with pytest.raises(ValueError):
        settings.update_settings({"theme": "neon"})
    with pytest.raises(ValueError):
        settings.update_settings({"default_step_timeout": 5})
    with pytest.raises(ValueError):
        settings.update_settings({"autoscroll_logs": "oui"})
    with pytest.raises(KeyError):
        settings.update_settings({"option_inconnue": 1})


def test_reset_settings():
    settings.update_settings({"theme": "light"})
    values = settings.reset_settings()
    assert values["theme"] == "dark"
