import re

RULES = [
    {
        "name": "git-manquant",
        "pattern": r"'git' is not recognized|git: command not found|No such file or directory: 'git'|xcrun: error",
        "action": "install_tool",
        "tool": "git",
    },
    {
        "name": "pip-python-incompatible",
        "pattern": r"requires a different python version|No matching distribution found|Requires-Python",
        "action": "python_compatible",
        "retry": 1,
    },
    {
        "name": "pip-package-inexistant",
        "pattern": r"No matching distribution found for ([A-Za-z0-9][A-Za-z0-9_.\-]*)",
        "action": "drop_unavailable_package",
        "retry": 2,
    },
    {
        "name": "pip-reseau",
        "pattern": r"Could not fetch URL|Connection (timed out|refused|reset)|Temporary failure in name resolution|SSLError|Read timed out|Name or service not known",
        "action": "retry",
        "retry": 3,
    },
    {
        "name": "pip-resolveur",
        "pattern": r"pip's dependency resolver|ResolutionImpossible|conflict is caused by",
        "action": "upgrade_pip",
        "retry": 2,
    },
    {
        "name": "torch-sans-cuda",
        "pattern": r"CUDA error|no kernel image is available|Torch not compiled with CUDA|Expected all tensors to be on the same device|No matching distribution found for torch",
        "action": "cpu_variant",
        "retry": 1,
    },
    {
        "name": "hf-hub-ancien",
        "pattern": r"No module named 'huggingface_hub\.commands'|ModuleNotFoundError.*huggingface_hub",
        "action": "pip_upgrade_package",
        "package": "huggingface_hub",
        "retry": 1,
    },
    {
        "name": "docker-manquant",
        "pattern": r"'docker' is not recognized|docker: command not found|No such file or directory: 'docker'|Cannot connect to the Docker daemon|docker: Error",
        "action": "install_tool",
        "tool": "docker",
    },
    {
        "name": "port-occupe",
        "pattern": r"address already in use|Errno 98|Errno 10048|Only one usage of each socket address|EADDRINUSE",
        "action": "free_port",
        "retry": 1,
    },
    {
        "name": "venv-casse",
        "pattern": r"ensurepip|venv creation failed|No module named pip|bad interpreter",
        "action": "recreate_venv",
        "retry": 1,
    },
    {
        "name": "ffmpeg-manquant",
        "pattern": r"'ffmpeg' is not recognized|ffmpeg: command not found|No such file or directory: 'ffmpeg'|ffmpeg executable not found|ffmpeg was not found",
        "action": "install_tool",
        "tool": "ffmpeg",
    },
    {
        "name": "espeak-manquant",
        "pattern": r"espeak.*(not found|not recognized|No such file)|Can't find espeak|espeak-ng.*not found",
        "action": "install_tool",
        "tool": "espeak",
    },
    {
        "name": "git-pull-non-ff",
        "pattern": r"Not possible to fast-forward|non-fast-forward|Need to specify how to reconcile divergent branches",
        "action": "git_reset_hard",
        "retry": 1,
    },
    {
        "name": "memoire-insuffisante",
        "pattern": r"Cannot allocate memory|MemoryError|out of memory|Killed process|CUDA out of memory",
        "action": "log_only",
        "retry": 0,
    },
]


def find_rules(text: str) -> list[dict]:
    found = []
    for rule in RULES:
        try:
            if re.search(rule["pattern"], text, re.IGNORECASE | re.MULTILINE):
                found.append(rule)
        except re.error:
            continue
    return found
