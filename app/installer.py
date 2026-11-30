import asyncio
import shutil
import time
import uuid

from app import repair, steps, storage
from app.runner import free_port
from app.updater import derive_update_steps


def _tail(text: str, n: int = 30) -> str:
    lines = text.splitlines()
    return "\n".join(lines[-n:]) if len(lines) > n else text


class JobManager:
    def __init__(self, bus, system_info: dict):
        self.bus = bus
        self.system = system_info
        self.jobs: dict[str, dict] = {}
        self.lock = asyncio.Lock()

    def create_job(self, project_id: str, kind: str = "install") -> dict:
        job = {
            "id": uuid.uuid4().hex[:12],
            "kind": kind,
            "project_id": project_id,
            "status": "pending",
            "steps": [],
            "error": None,
            "created_at": time.time(),
        }
        self.jobs[job["id"]] = job
        return job

    def get_job(self, job_id: str) -> dict | None:
        return self.jobs.get(job_id)

    def active_job_for(self, project_id: str) -> dict | None:
        return next(
            (j for j in self.jobs.values()
             if j["project_id"] == project_id and j["status"] in ("pending", "running")),
            None,
        )

    async def run_install(self, project: dict, job: dict) -> dict:
        all_steps = list(project.get("install", {}).get("steps", [])) + list(project.get("post_install", []))
        job = await self.run_steps(project, all_steps, job, "install")
        if job["status"] == "success":
            storage.mark_installed(project["id"])
        return job

    async def run_update(self, project: dict, job: dict) -> dict:
        return await self.run_steps(project, derive_update_steps(project), job, "update")

    async def run_steps(self, project: dict, all_steps: list, job: dict, kind: str) -> dict:
        async with self.lock:
            job["status"] = "running"
            pid = project["id"]
            src = f"{kind}:{pid}"
            verb = "Installation" if kind == "install" else "Mise à jour"
            done = "installé" if kind == "install" else "mis à jour"
            self.bus.publish(src, "info", f"{verb} de {project['name']} démarrée.")
            self.bus.publish("app", "info", f"{verb} de '{project['name']}' démarrée.")
            for i, step in enumerate(all_steps):
                job["steps"].append({
                    "id": step.get("id", f"step-{i}"),
                    "label": step.get("label") or step.get("type", f"step-{i}"),
                    "status": "pending",
                })
            try:
                for step, job_step in zip(all_steps, job["steps"]):
                    await self._run_step_with_repair(project, step, job_step, src)
                job["status"] = "success"
                self.bus.publish(src, "success", f"{project['name']} {done} avec succès.")
                self.bus.publish("app", "success", f"Projet '{project['name']}' {done}.")
            except Exception as exc:
                job["status"] = "failed"
                job["error"] = str(exc)
                self.bus.publish(src, "error", f"Échec ({kind}) de {project['name']}: {exc}")
                self.bus.publish("app", "error", f"Échec ({kind}) de '{project['name']}' (voir le terminal).")
            job["finished_at"] = time.time()
            return job

    async def _run_step_with_repair(self, project: dict, step: dict, job_step: dict, src: str) -> None:
        platform_filter = step.get("platform")
        if platform_filter not in (None, "any", steps.current_platform()):
            job_step["status"] = "skipped"
            self.bus.publish(src, "info", f"Étape ignorée (plateforme {platform_filter}): {step.get('label') or step['type']}")
            return
        attempts = 0
        max_attempts = 1
        while True:
            attempts += 1
            job_step["status"] = "running"
            label = step.get("label") or step["type"]
            suffix = f" (tentative {attempts})" if attempts > 1 else ""
            self.bus.publish(src, "info", f"▶ {label}{suffix}")
            try:
                await steps.run_step(step, project, self.system, src, self.bus)
                job_step["status"] = "success"
                return
            except Exception as exc:
                if not isinstance(exc, steps.StepError):
                    exc = steps.StepError(f"Erreur interne: {exc!r}", "")
                job_step["status"] = "error"
                detail = str(exc) + ("\n" + _tail(exc.output) if exc.output else "")
                self.bus.publish(src, "error", f"Erreur à l'étape '{label}': {detail}")
                text = f"{exc.output}\n{exc}"
                rules = repair.find_rules(text)
                for rule in rules:
                    max_attempts = max(max_attempts, 1 + int(rule.get("retry", 0)))
                applied = False
                for rule in rules:
                    ok = await self._apply_rule(rule, step, project, src)
                    if ok:
                        applied = True
                        self.bus.publish(src, "warn", f"🔧 Réparation appliquée ({rule['name']}).")
                        break
                if applied and attempts < max_attempts:
                    continue
                if step.get("optional"):
                    job_step["status"] = "skipped"
                    self.bus.publish(src, "warn", f"Étape optionnelle ignorée: {label}")
                    return
                raise

    async def _apply_rule(self, rule: dict, step: dict, project: dict, src: str) -> bool:
        action = rule["action"]

        def log(line, level="info"):
            self.bus.publish(src, level, line)

        if action == "retry":
            return True
        if action == "log_only":
            log("Conseil: utilisez un modèle plus petit ou fermez d'autres applications.", "warn")
            return False
        if action == "upgrade_pip":
            python = steps.python_for_venv(step.get("venv") or project.get("_venv"))
            await steps.stream_cmd(
                [python, "-m", "pip", "install", "-U", "pip", "setuptools", "wheel"],
                timeout=600, log=log,
            )
            return True
        if action == "cpu_variant":
            variants = step.get("variants") or []
            cpu = next((v for v in variants if "cpu" in str(v.get("name", "")).lower()), None)
            if cpu:
                for k, v in cpu.items():
                    if k != "name":
                        step[k] = v
                log("Variante CPU de torch sélectionnée.")
                return True
            return False
        if action == "recreate_venv":
            venv = step.get("path") or project.get("_venv")
            if venv:
                shutil.rmtree(venv, ignore_errors=True)
                log("Environnement virtuel recréé.")
                return True
            return False
        if action == "install_tool":
            tool = rule.get("tool", "git")
            if steps.current_platform() == "windows":
                winget_id = {
                    "git": "Git.Git",
                    "ffmpeg": "Gyan.FFmpeg",
                    "espeak": "eSpeak-NG.eSpeak-NG",
                }.get(tool, f"{tool}.{tool}")
                await steps.stream_cmd(
                    ["winget", "install", "--id", winget_id, "-e",
                     "--accept-package-agreements", "--accept-source-agreements"],
                    timeout=3600, log=log,
                )
                return True
            log(f"Outil '{tool}' requis: installez-le manuellement (ex: sudo apt install {tool}).", "warn")
            return False
        if action == "free_port":
            port = project.get("run", {}).get("port")
            if port:
                return await free_port(port, log)
            return False
        if action == "git_reset_hard":
            cmd = step.get("cmd")
            if isinstance(cmd, list) and "-C" in cmd:
                repo = cmd[cmd.index("-C") + 1]
                await steps.stream_cmd(["git", "-C", repo, "fetch", "origin"], timeout=3600, log=log)
                await steps.stream_cmd(["git", "-C", repo, "reset", "--hard", "origin/HEAD"], timeout=600, log=log)
                log("Dépôt réinitialisé sur origin/HEAD.")
                return True
            return False
        return False
