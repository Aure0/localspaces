import os
from pathlib import Path

APP_NAME = "LocalSpaces"
VERSION = "0.1.2"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8787
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1", "[::1]"}


def home_dir() -> Path:
    override = os.environ.get("LOCALSPACES_HOME")
    base = Path(override).expanduser() if override else Path.home() / ".localspaces"
    base.mkdir(parents=True, exist_ok=True)
    return base


def projects_dir() -> Path:
    d = home_dir() / "projects"
    d.mkdir(parents=True, exist_ok=True)
    return d


def is_loopback(host: str) -> bool:
    return host in LOOPBACK_HOSTS or os.environ.get("LOCALSPACES_ALLOW_REMOTE") == "1"
