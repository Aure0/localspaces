import asyncio
import os
import re
import signal
import socket
import subprocess
import threading
import time
import urllib.request


def port_in_use(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex((host, port)) == 0


def _kill_pids(pids: list[str], log) -> None:
    for pid in pids:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", pid, "/T", "/F"], capture_output=True)
        else:
            try:
                os.kill(int(pid), signal.SIGTERM)
            except (ProcessLookupError, ValueError):
                pass
    if pids:
        log(f"Processus libérés: {', '.join(pids)}")


def _pids_on_port(port: int) -> list[str]:
    pids: list[str] = []
    if os.name == "nt":
        proc = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, timeout=15)
        for line in proc.stdout.splitlines():
            if (f":{port} " in line or f":{port}]" in line) and "LISTENING" in line.upper():
                parts = line.split()
                if parts and parts[-1].isdigit():
                    pids.append(parts[-1])
    else:
        for tool_cmd in (["lsof", "-ti", f"tcp:{port}", "-sTCP:LISTEN"], ["fuser", f"{port}/tcp"]):
            try:
                proc = subprocess.run(tool_cmd, capture_output=True, text=True, timeout=10)
                if proc.returncode == 0:
                    pids.extend(p for p in proc.stdout.split() if p.isdigit())
                    break
            except Exception:
                continue
        if not pids:
            try:
                proc = subprocess.run(["ss", "-ltnp"], capture_output=True, text=True, timeout=10)
                if proc.returncode == 0:
                    for line in proc.stdout.splitlines():
                        if f":{port} " in line:
                            pids.extend(m.group(1) for m in re.finditer(r"pid=(\d+)", line))
            except Exception:
                pass
    return sorted(set(pids))


async def free_port(port: int, log) -> bool:
    pids = await asyncio.to_thread(_pids_on_port, port)
    if not pids:
        return not port_in_use(port)
    _kill_pids(pids, log)
    await asyncio.sleep(1)
    return not port_in_use(port)


class Runner:
    def __init__(self, bus):
        self.bus = bus
        self.procs: dict[str, dict] = {}

    def _alive(self, entry: dict) -> bool:
        return entry["proc"].poll() is None

    def status(self, project_id: str) -> dict:
        entry = self.procs.get(project_id)
        run_url = None
        if entry:
            run_url = entry["project"].get("run", {}).get("url")
            if self._alive(entry):
                return {
                    "running": True,
                    "status": entry["status"],
                    "pid": entry["proc"].pid,
                    "url": run_url,
                    "started_at": entry["started_at"],
                }
            return {"running": False, "status": entry["status"], "pid": None, "url": run_url, "started_at": entry["started_at"]}
        return {"running": False, "status": "stopped", "pid": None, "url": None, "started_at": None}

    async def start(self, project: dict) -> dict:
        pid = project["id"]
        src = f"project:{pid}"
        existing = self.procs.get(pid)
        if existing and self._alive(existing):
            return self.status(pid)
        run = project["run"]
        port = run.get("port")
        if port and port_in_use(port):
            self.bus.publish(src, "warn", f"Le port {port} est occupé, tentative de libération…")
            await free_port(port, lambda l, lvl="info": self.bus.publish(src, lvl, l))
            if port_in_use(port):
                raise RuntimeError(f"Le port {port} est toujours occupé")
        cmd = run["cmd"]
        env = dict(os.environ)
        env.update(run.get("env", {}))
        kwargs = {}
        if os.name == "nt":
            kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            kwargs["start_new_session"] = True
        try:
            proc = subprocess.Popen(
                [str(c) for c in cmd],
                cwd=run.get("cwd"),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                **kwargs,
            )
        except FileNotFoundError as exc:
            self.bus.publish(src, "error", f"Commande introuvable: {cmd[0]} — le projet est-il bien installé ?")
            raise RuntimeError(f"Commande introuvable: {cmd[0]} (projet non installé ?)") from exc
        entry = {
            "proc": proc,
            "project": project,
            "started_at": time.time(),
            "status": "starting",
            "src": src,
        }
        self.procs[pid] = entry
        self.bus.publish(src, "info", f"Lancement: {' '.join(str(c) for c in cmd)}")
        self.bus.publish("app", "info", f"{project['name']} démarré (pid {proc.pid}).")
        threading.Thread(target=self._pump, args=(entry,), daemon=True).start()
        asyncio.create_task(self._monitor(entry))
        hc = run.get("healthcheck")
        if hc:
            asyncio.create_task(self._healthcheck(entry, hc))
        return self.status(pid)

    def _pump(self, entry: dict) -> None:
        proc = entry["proc"]
        try:
            for line in proc.stdout:
                self.bus.publish(entry["src"], "info", line.rstrip("\n"))
        except Exception:
            pass

    async def _monitor(self, entry: dict) -> None:
        proc = entry["proc"]
        rc = await asyncio.to_thread(proc.wait)
        entry["status"] = "stopped" if rc == 0 else "error"
        level = "info" if rc == 0 else "error"
        self.bus.publish(entry["src"], level, f"Processus terminé (code {rc}).")

    async def stop_all(self) -> None:
        for pid in list(self.procs):
            await self.stop(pid)

    async def _healthcheck(self, entry: dict, hc: dict) -> None:
        url = hc["url"]
        deadline = time.time() + int(hc.get("timeout_s", 180))
        while time.time() < deadline:
            if entry["proc"].poll() is not None:
                return
            try:
                with urllib.request.urlopen(url, timeout=3) as resp:
                    if resp.status < 500:
                        entry["status"] = "running"
                        self.bus.publish(entry["src"], "success", f"Prêt: {url}")
                        return
            except Exception:
                await asyncio.sleep(2)
        if entry["proc"].poll() is None:
            entry["status"] = "running"
            self.bus.publish(entry["src"], "warn", f"Healthcheck dépassé, le service démarre peut-être plus lentement: {url}")

    async def stop(self, project_id: str) -> bool:
        entry = self.procs.get(project_id)
        if not entry:
            return False
        proc = entry["proc"]
        if proc.poll() is None:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
            else:
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                except ProcessLookupError:
                    pass
                await asyncio.sleep(1)
                if proc.poll() is None:
                    try:
                        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                    except ProcessLookupError:
                        pass
        entry["status"] = "stopped"
        self.bus.publish(entry["src"], "info", "Arrêté.")
        self.bus.publish("app", "info", f"{entry['project']['name']} arrêté.")
        return True
