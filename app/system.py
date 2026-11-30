import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from app.config import home_dir

_CACHE: dict = {"ts": 0.0, "data": None}
CACHE_TTL = 60


def _run(cmd, timeout: int = 10):
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except Exception:
        return None, ""


def _gb_from_kb(kb: float) -> float:
    return round(kb * 1024 / 2**30, 1)


def _linux_distro() -> str:
    try:
        rel = {}
        for line in Path("/etc/os-release").read_text(encoding="utf-8").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                rel[k] = v.strip('"')
        return rel.get("PRETTY_NAME") or rel.get("NAME") or "Linux"
    except Exception:
        return "Linux"


def _is_wsl() -> bool:
    try:
        return "microsoft" in Path("/proc/version").read_text(encoding="utf-8", errors="ignore").lower()
    except Exception:
        return False


def _os_info() -> dict:
    info = {
        "system": platform.system(),
        "release": platform.release(),
        "version": platform.version(),
        "machine": platform.machine(),
    }
    system = platform.system()
    if system == "Windows":
        try:
            ver = platform.win32_ver()
            info["edition"] = f"Windows {ver[0]} ({ver[1]}) {ver[2]}".strip()
        except Exception:
            info["edition"] = "Windows"
    elif system == "Linux":
        info["distro"] = _linux_distro()
        info["wsl"] = _is_wsl()
    elif system == "Darwin":
        info["edition"] = f"macOS {platform.mac_ver()[0]}"
    return info


def _cpu_info() -> dict:
    model = platform.processor() or ""
    system = platform.system()
    if system == "Linux" and not model:
        try:
            for line in Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.lower().startswith("model name"):
                    model = line.split(":", 1)[1].strip()
                    break
        except Exception:
            pass
    if system == "Windows" and not model:
        rc, out = _run([
            "powershell", "-NoProfile", "-Command",
            "(Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Name)",
        ])
        if rc == 0 and out.strip():
            model = out.strip().splitlines()[0]
    return {"model": model or "Inconnu", "cores": os.cpu_count() or 0}


def _ram_info() -> dict:
    total = available = None
    system = platform.system()
    if system == "Linux":
        try:
            vals = {}
            for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    parts = v.strip().split()
                    if parts and parts[0].isdigit():
                        vals[k] = int(parts[0])
            if "MemTotal" in vals:
                total = _gb_from_kb(vals["MemTotal"])
                available = _gb_from_kb(vals.get("MemAvailable", vals.get("MemFree", 0)))
        except Exception:
            pass
    elif system == "Windows":
        rc, out = _run([
            "powershell", "-NoProfile", "-Command",
            "Get-CimInstance Win32_OperatingSystem | Select-Object TotalVisibleMemorySize,FreePhysicalMemory | ConvertTo-Json",
        ])
        if rc == 0:
            try:
                d = json.loads(out)
                total = _gb_from_kb(d["TotalVisibleMemorySize"])
                available = _gb_from_kb(d["FreePhysicalMemory"])
            except Exception:
                pass
    elif system == "Darwin":
        rc, out = _run(["sysctl", "-n", "hw.memsize"])
        if rc == 0 and out.strip().isdigit():
            total = round(int(out.strip()) / 2**30, 1)
    return {"total_gb": total, "available_gb": available}


def _cuda_version():
    rc, out = _run(["nvcc", "--version"], timeout=15)
    if rc == 0:
        m = re.search(r"release\s+(\d+\.\d+)", out)
        if m:
            return m.group(1)
    return None


def _gpu_info() -> dict:
    gpus: list[dict] = []
    rc, out = _run([
        "nvidia-smi", "--query-gpu=name,memory.total,driver_version",
        "--format=csv,noheader",
    ], timeout=20)
    if rc == 0 and out.strip():
        for line in out.strip().splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 2:
                mem = parts[1].split()[0] if parts[1] else ""
                gpus.append({
                    "vendor": "NVIDIA",
                    "name": parts[0],
                    "memory_mb": int(mem) if mem.isdigit() else None,
                    "driver": parts[2] if len(parts) > 2 else None,
                    "cuda": _cuda_version(),
                })
    else:
        rc, _ = _run(["rocminfo"], timeout=20)
        if rc == 0:
            gpus.append({"vendor": "AMD", "name": "AMD GPU (ROCm)", "rocm": True})
        if platform.system() == "Darwin" and platform.machine() == "arm64":
            gpus.append({"vendor": "Apple", "name": "Apple Silicon (Metal)", "metal": True})
        if not gpus and platform.system() == "Windows":
            rc, out = _run([
                "powershell", "-NoProfile", "-Command",
                "Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name",
            ])
            if rc == 0:
                for name in (l.strip() for l in out.splitlines()):
                    if name:
                        gpus.append({"vendor": "other", "name": name})
    nvidia = any(g.get("vendor") == "NVIDIA" for g in gpus)
    return {
        "gpus": gpus,
        "cuda_available": nvidia,
        "gpu_recommended_ok": nvidia or any(g.get("metal") or g.get("rocm") for g in gpus),
    }


def _disk_info(path) -> dict:
    try:
        usage = shutil.disk_usage(str(path))
        return {
            "path": str(path),
            "total_gb": round(usage.total / 2**30, 1),
            "used_gb": round(usage.used / 2**30, 1),
            "free_gb": round(usage.free / 2**30, 1),
        }
    except Exception:
        return {"path": str(path), "total_gb": None, "used_gb": None, "free_gb": None}


def _python_info() -> dict:
    rc, out = _run([sys.executable, "-m", "pip", "--version"], timeout=15)
    pip_version = None
    if rc == 0:
        m = re.search(r"pip\s+(\S+)", out)
        if m:
            pip_version = m.group(1)
    return {
        "version": platform.python_version(),
        "executable": sys.executable,
        "pip_version": pip_version,
    }


def _tool_version(cmd) -> str | None:
    rc, out = _run(cmd, timeout=10)
    if rc == 0 and out.strip():
        return out.strip().splitlines()[0]
    return None


def _tools_info() -> dict:
    tools = {}
    checks = {
        "git": ["git", "--version"],
        "conda": ["conda", "--version"],
        "docker": ["docker", "--version"],
        "winget": ["winget", "--version"],
        "choco": ["choco", "--version"],
        "brew": ["brew", "--version"],
        "nvcc": ["nvcc", "--version"],
        "nvidia-smi": ["nvidia-smi", "--version"],
        "ffmpeg": ["ffmpeg", "-version"],
    }
    for name, cmd in checks.items():
        path = shutil.which(cmd[0])
        tools[name] = {"present": path is not None, "version": _tool_version(cmd) if path else None}
    return tools


def _is_admin() -> bool:
    if platform.system() == "Windows":
        rc, _ = _run(["net", "session"], timeout=10)
        return rc == 0
    try:
        return os.geteuid() == 0
    except Exception:
        return False


def detect(home=None) -> dict:
    home = home or home_dir()
    return {
        "os": _os_info(),
        "cpu": _cpu_info(),
        "ram": _ram_info(),
        "gpus": _gpu_info(),
        "disk": _disk_info(home),
        "python": _python_info(),
        "tools": _tools_info(),
        "admin": _is_admin(),
        "platform": platform.platform(),
        "detected_at": time.time(),
    }


def detect_cached(max_age: int = CACHE_TTL) -> dict:
    now = time.time()
    if _CACHE["data"] is None or now - _CACHE["ts"] > max_age:
        _CACHE["data"] = detect()
        _CACHE["ts"] = now
    return _CACHE["data"]
