import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

_OPS = {
    ">=": lambda v, t: v >= t,
    "<=": lambda v, t: v <= t,
    ">": lambda v, t: v > t,
    "<": lambda v, t: v < t,
    "==": lambda v, t: v[: len(t)] == t,
    "!=": lambda v, t: v[: len(t)] != t,
}


def parse_requires(spec: str) -> list:
    clauses = []
    for part in str(spec).split(","):
        part = part.strip()
        m = re.match(r"(>=|<=|==|!=|>|<)\s*(\d+(?:\.\d+){0,2})$", part)
        if not m:
            raise ValueError(f"clause non supportée: {part!r} (attendu ex: '>=3.10,<3.13')")
        clauses.append((m.group(1), tuple(int(x) for x in m.group(2).split("."))))
    if not clauses:
        raise ValueError("spec vide")
    return clauses


def satisfies(version, spec: str) -> bool:
    v = tuple(int(x) for x in version)[:3]
    v = v + (0,) * (3 - len(v))
    for op, t in parse_requires(spec):
        t = t + (0,) * (3 - len(t))
        if not _OPS[op](v, t):
            return False
    return True


def _probe(argv) -> tuple | None:
    try:
        proc = subprocess.run(
            [*argv, "-c", "import sys; print('%d.%d.%d' % sys.version_info[:3])"],
            capture_output=True, text=True, timeout=10,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return tuple(int(x) for x in proc.stdout.strip().split("."))
    except Exception:
        pass
    return None


def discover_pythons() -> list[dict]:
    found: dict[str, dict] = {}

    def add(argv):
        key = " ".join(argv)
        if key in found:
            return
        v = _probe(argv)
        if v:
            found[key] = {"argv": list(argv), "version": v}

    add([sys.executable])
    if os.name == "nt":
        try:
            proc = subprocess.run(["py", "-0p"], capture_output=True, text=True, timeout=15)
            for line in proc.stdout.splitlines():
                m = re.match(r"\s*-V:(\d+\.\d+)\s*\*?\s*(\S.*)?", line)
                if m:
                    tag, path = m.group(1), (m.group(2) or "").strip()
                    if path.lower().endswith(".exe") and os.path.exists(path):
                        add([path])
                    add(["py", f"-{tag}"])
        except Exception:
            pass
    else:
        for name in ["python3", "python"] + [f"python3.{m}" for m in range(13, 8, -1)]:
            p = shutil.which(name)
            if p:
                add([p])
        for base in ("/usr/bin", "/usr/local/bin", "/opt/homebrew/bin"):
            if not Path(base).is_dir():
                continue
            for f in sorted(Path(base).glob("python3.*")):
                if re.fullmatch(r"python3\.\d+", f.name):
                    add([str(f)])
    return sorted(found.values(), key=lambda d: d["version"], reverse=True)


def find_compatible(spec: str, exclude_current: bool = False) -> list[dict]:
    cands = discover_pythons()
    if exclude_current:
        cands = [c for c in cands if c["argv"] != [sys.executable]]
    return [c for c in cands if satisfies(c["version"], spec)]


def pick_install_target(spec: str) -> str | None:
    for minor in range(13, 9, -1):
        if satisfies((3, minor, 0), spec):
            return f"Python.Python.3.{minor}"
    return None
