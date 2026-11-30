import asyncio
import hashlib
import json
import os
import platform
import shlex
import shutil
import sys
import urllib.request
from collections import deque
from pathlib import Path

from app import settings as settings_mod


class StepError(Exception):
    def __init__(self, message: str, output: str = ""):
        super().__init__(message)
        self.output = output


def current_platform() -> str:
    s = platform.system().lower()
    return {"windows": "windows", "linux": "linux", "darwin": "darwin"}.get(s, s)


def _venv_rel_parts(platform_name: str) -> tuple[str, str]:
    return ("Scripts", "python.exe") if platform_name == "nt" else ("bin", "python")


def python_for_venv(venv: str | None, platform_name: str | None = None) -> str:
    if venv:
        p = Path(venv).joinpath(*_venv_rel_parts(platform_name or os.name))
        if p.exists():
            return str(p)
    return sys.executable


async def stream_cmd(cmd, cwd=None, env=None, timeout: int | None = None, shell: bool = False, log=None):
    s = settings_mod.get_settings()
    if timeout is None:
        timeout = int(s.get("default_step_timeout", 1800))
    merged = dict(os.environ)
    merged.update(env or {})
    if s.get("http_proxy"):
        merged["HTTP_PROXY"] = merged["http_proxy"] = s["http_proxy"]
    if s.get("https_proxy"):
        merged["HTTPS_PROXY"] = merged["https_proxy"] = s["https_proxy"]
    if shell:
        shown = cmd if isinstance(cmd, str) else " ".join(map(str, cmd))
        proc = await asyncio.create_subprocess_shell(
            shown,
            cwd=cwd, env=merged,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
        )
    else:
        argv = shlex.split(cmd) if isinstance(cmd, str) else [str(c) for c in cmd]
        shown = " ".join(argv)
        proc = await asyncio.create_subprocess_exec(
            *argv,
            cwd=cwd, env=merged,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
        )
    output: deque = deque(maxlen=2000)
    assert proc.stdout is not None
    loop = asyncio.get_running_loop()
    deadline = loop.time() + max(int(timeout), 1)
    timed_out = False
    try:
        while True:
            remaining = deadline - loop.time()
            if remaining <= 0:
                timed_out = True
                break
            try:
                line = await asyncio.wait_for(proc.stdout.readline(), timeout=remaining)
            except asyncio.TimeoutError:
                timed_out = True
                break
            if not line:
                break
            text = line.decode(errors="replace").rstrip()
            output.append(text)
            if log:
                log(text)
    except asyncio.CancelledError:
        proc.kill()
        await proc.wait()
        raise
    if timed_out:
        proc.kill()
        await proc.wait()
        raise StepError(f"Délai dépassé après {timeout}s : {shown}", "\n".join(output))
    rc = await proc.wait()
    if rc != 0:
        raise StepError(f"Commande échouée (code {rc}) : {shown}", "\n".join(output))
    return list(output)


def _download(url: str, dest: Path, sha256: str | None, log) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    try:
        with urllib.request.urlopen(url, timeout=60) as resp, open(tmp, "wb") as fh:
            total = 0
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                fh.write(chunk)
                total += len(chunk)
                if log and total % (50 << 20) < (1 << 20):
                    log(f"Téléchargement {dest.name}: {round(total / 2**20)} Mo")
        if sha256:
            h = hashlib.sha256()
            with open(tmp, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    h.update(chunk)
            if h.hexdigest().lower() != sha256.lower():
                raise StepError(f"Somme de contrôle invalide pour {dest.name}", "")
        tmp.replace(dest)
    except StepError:
        tmp.unlink(missing_ok=True)
        raise
    except Exception as exc:
        tmp.unlink(missing_ok=True)
        raise StepError(f"Téléchargement impossible ({url}): {exc}", "")


async def run_step(step: dict, project: dict, system: dict, src: str, bus) -> None:
    t = step["type"]

    def log(line, level="info"):
        bus.publish(src, level, line)

    if t == "venv":
        path = Path(step["path"])
        base = shlex.split(step["python"]) if step.get("python") else [sys.executable]
        if not (path / "pyvenv.cfg").exists():
            log(f"Création de l'environnement virtuel: {path} (Python: {' '.join(base)})")
            await stream_cmd([*base, "-m", "venv", str(path)], timeout=600, log=log)
    elif t == "git_clone":
        dest = Path(step["dest"])
        url = step["url"]
        if (dest / ".git").exists():
            log(f"Mise à jour du dépôt {dest}")
            await stream_cmd(["git", "-C", str(dest), "pull", "--ff-only"], timeout=1200, log=log)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            full = bool(settings_mod.get_settings().get("full_git_clone"))
            cmd = ["git", "clone"] + ([] if full else ["--depth", "1"]) + [url, str(dest)]
            log(f"Clonage de {url}{' (complet)' if full else ''}")
            await stream_cmd(cmd, timeout=7200, log=log)
    elif t == "pip_install":
        python = python_for_venv(step.get("venv"))
        if step.get("variants") and not step.get("extra_index_url") and not step.get("requirements"):
            for k, v in step["variants"][0].items():
                if k != "name":
                    step[k] = v
        cmd = [python, "-m", "pip", "install", "--disable-pip-version-check"]
        if step.get("upgrade"):
            cmd.append("-U")
        if step.get("index_url"):
            cmd += ["--index-url", step["index_url"]]
        if step.get("extra_index_url"):
            cmd += ["--extra-index-url", step["extra_index_url"]]
        if step.get("requirements"):
            cmd += ["-r", step["requirements"]]
        cmd += list(step.get("packages", []))
        log(f"pip install: {' '.join(step.get('packages', [])) or step.get('requirements', '')}".strip())
        await stream_cmd(cmd, cwd=step.get("cwd"), timeout=step.get("timeout"), log=log)
    elif t == "command":
        cmd = step["cmd"]
        shell = bool(step.get("shell", False))
        await stream_cmd(cmd, cwd=step.get("cwd"), env=step.get("env"), timeout=step.get("timeout"), shell=shell, log=log)
    elif t == "powershell":
        await stream_cmd(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", step["script"]],
            cwd=step.get("cwd"), timeout=step.get("timeout"), log=log,
        )
    elif t == "winget":
        package_id = step.get("package_id") or step.get("id_pkg")
        try:
            await stream_cmd(
                ["winget", "install", "--id", package_id, "-e", "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity"],
                timeout=7200, log=log,
            )
        except StepError as exc:
            out = (exc.output or "").lower()
            if any(s in out for s in ("already installed", "déjà installé", "no applicable upgrade", "aucune version de package plus récente", "0x8a15")):
                log(f"{package_id} est déjà installé.")
                return
            raise
    elif t == "brew":
        await stream_cmd(["brew", "install", step["package"]], timeout=7200, log=log)
    elif t == "download":
        dest = Path(step["dest"])
        log(f"Téléchargement de {step['url']} vers {dest}")
        await asyncio.to_thread(_download, step["url"], dest, step.get("sha256"), log)
    elif t == "hf_download":
        python = python_for_venv(step.get("venv") or project.get("_venv"))
        await stream_cmd([python, "-m", "pip", "install", "-U", "--disable-pip-version-check", "huggingface_hub"], timeout=600, log=log)
        params = {"repo_id": step["repo_id"]}
        if step.get("dest"):
            params["local_dir"] = step["dest"]
        if step.get("include"):
            params["allow_patterns"] = list(step["include"])
        if step.get("exclude"):
            params["ignore_patterns"] = list(step["exclude"])
        env = {}
        hf = settings_mod.get_settings().get("hf_endpoint")
        if hf:
            params["endpoint"] = hf
            env["HF_ENDPOINT"] = hf
        code = (
            "import json,sys;"
            "from huggingface_hub import snapshot_download;"
            "snapshot_download(**json.loads(sys.argv[1]))"
        )
        log(f"Téléchargement du modèle {step['repo_id']}")
        await stream_cmd([python, "-c", code, json.dumps(params)], env=env or None, timeout=step.get("timeout"), log=log)
    elif t == "script":
        python = python_for_venv(step.get("venv") or project.get("_venv"))
        await stream_cmd([python, step["path"], *step.get("args", [])], cwd=step.get("cwd"), timeout=step.get("timeout"), log=log)
    elif t == "write_file":
        p = Path(step["path"])
        if step.get("if_missing") and p.exists():
            log(f"{p} existe d\u00e9j\u00e0, conserv\u00e9.")
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            if step.get("from"):
                shutil.copyfile(step["from"], p)
            else:
                p.write_text(step.get("content", ""), encoding="utf-8")
            log(f"\u00c9criture de {p}")
    else:
        raise StepError(f"Type d'étape inconnu: {t}", "")
