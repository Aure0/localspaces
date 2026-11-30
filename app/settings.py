from app import storage

SCHEMA = [
    {
        "id": "general",
        "name": "Général",
        "options": [
            {"key": "open_browser_on_start", "label": "Ouvrir le navigateur au démarrage", "type": "bool", "default": False,
             "desc": "Ouvre http://127.0.0.1:8787 automatiquement au lancement de LocalSpaces."},
            {"key": "language", "label": "Langue de l'interface", "type": "select", "choices": ["fr"], "default": "fr",
             "desc": "Français actuellement ; d'autres langues arriveront."},
        ],
    },
    {
        "id": "appearance",
        "name": "Apparence",
        "options": [
            {"key": "theme", "label": "Thème", "type": "select", "choices": ["dark", "light", "auto"], "default": "dark",
             "desc": "Sombre, clair, ou automatique (suit le système)."},
            {"key": "density", "label": "Densité", "type": "select", "choices": ["comfortable", "compact"], "default": "comfortable",
             "desc": "Compact réduit les espacements pour afficher plus de projets."},
            {"key": "terminal_height", "label": "Hauteur du terminal (px)", "type": "int", "min": 120, "max": 800, "default": 260,
             "desc": "Hauteur initiale du panneau de logs en bas de page."},
            {"key": "autoscroll_logs", "label": "Auto-défilement des logs", "type": "bool", "default": True,
             "desc": "Le terminal suit automatiquement les nouveaux logs."},
        ],
    },
    {
        "id": "install",
        "name": "Installation",
        "options": [
            {"key": "default_step_timeout", "label": "Timeout par défaut d'une étape (s)", "type": "int", "min": 60, "max": 86400, "default": 1800,
             "desc": "Délai maximal d'exécution d'une étape d'installation (hors timeout propre à l'étape)."},
            {"key": "repair_max_retries", "label": "Tentatives max après réparation", "type": "int", "min": 0, "max": 10, "default": 3,
             "desc": "Nombre maximal de nouvelles tentatives après application d'une règle de réparation."},
            {"key": "auto_install_missing_tools", "label": "Installer automatiquement les outils manquants", "type": "bool", "default": True,
             "desc": "git, ffmpeg, espeak-ng et Python compatible via winget (Windows) en cas de réparation."},
            {"key": "force_cpu", "label": "Forcer la variante CPU de PyTorch", "type": "bool", "default": False,
             "desc": "Même avec un GPU NVIDIA, installe torch en version CPU."},
            {"key": "full_git_clone", "label": "Clonage git complet (sans --depth 1)", "type": "bool", "default": False,
             "desc": "Utile pour pouvoir changer de branche ; plus lent et plus lourd."},
            {"key": "http_proxy", "label": "Proxy HTTP", "type": "str", "default": "",
             "desc": "Ex: http://proxy.entreprise:8080 — transmis à pip et aux téléchargements."},
            {"key": "https_proxy", "label": "Proxy HTTPS", "type": "str", "default": "", "desc": "Ex: http://proxy.entreprise:8080"},
            {"key": "hf_endpoint", "label": "Miroir Hugging Face (HF_ENDPOINT)", "type": "str", "default": "",
             "desc": "Ex: https://hf-mirror.com pour télécharger les modèles via un miroir."},
        ],
    },
    {
        "id": "run",
        "name": "Lancement",
        "options": [
            {"key": "auto_start_projects", "label": "Projets à démarrer automatiquement", "type": "list", "default": [],
             "desc": "Liste d'identifiants de projets (ex: ollama, comfyui) démarrés au lancement de LocalSpaces s'ils sont installés."},
            {"key": "open_on_start", "label": "Ouvrir le navigateur au lancement d'un projet", "type": "bool", "default": False,
             "desc": "Ouvre l'URL du projet dans le navigateur quand il passe à « en cours »."},
            {"key": "close_projects_on_exit", "label": "Arrêter les projets à la fermeture", "type": "bool", "default": True,
             "desc": "Arrête proprement tous les projets en cours quand le serveur s'arrête."},
            {"key": "healthcheck_timeout", "label": "Timeout du healthcheck (s)", "type": "int", "min": 30, "max": 3600, "default": 180,
             "desc": "Délai d'attente de la réponse HTTP d'un projet lancé avant de considérer qu'il démarre lentement."},
        ],
    },
    {
        "id": "logs",
        "name": "Logs",
        "options": [
            {"key": "log_min_level", "label": "Niveau minimal affiché", "type": "select", "choices": ["info", "warn", "error"], "default": "info",
             "desc": "Filtre le flux SSE du terminal (info = tout, warn = avertissements et erreurs, error = erreurs seules)."},
            {"key": "log_timestamps", "label": "Afficher les horodatages", "type": "bool", "default": True},
            {"key": "log_history_lines", "label": "Lignes d'historique conservées par source", "type": "int", "min": 100, "max": 20000, "default": 2000,
             "desc": "Taille des anneaux de logs en mémoire (et rejoués aux nouveaux clients SSE)."},
            {"key": "log_to_file", "label": "Écrire les logs dans app.log", "type": "bool", "default": True,
             "desc": "Journal fichier dans ~/.localspaces/logs/app.log (redémarrage requis)."},
        ],
    },
    {
        "id": "system",
        "name": "Système",
        "options": [
            {"key": "show_compat_warnings", "label": "Afficher les avertissements de compatibilité", "type": "bool", "default": True,
             "desc": "⚠ RAM/disque/GPU insuffisants affichés sur les cartes de projets."},
            {"key": "system_refresh_seconds", "label": "Intervalle de rafraîchissement des specs (s)", "type": "int", "min": 10, "max": 600, "default": 60,
             "desc": "Durée de validité du cache de détection système (GET /api/system)."},
        ],
    },
    {
        "id": "advanced",
        "name": "Avancé",
        "options": [
            {"key": "allow_remote", "label": "Autoriser une écoute non locale", "type": "bool", "default": False,
             "desc": "DANGEREUX : équivalent à LOCALSPACES_ALLOW_REMOTE=1. L'API permet de lancer des processus : n'exposez jamais LocalSpaces au réseau. Redémarrage requis."},
        ],
    },
]


def _defaults() -> dict:
    return {opt["key"]: opt["default"] for cat in SCHEMA for opt in cat["options"]}


def _option(key: str) -> dict | None:
    for cat in SCHEMA:
        for opt in cat["options"]:
            if opt["key"] == key:
                return opt
    return None


def get_settings() -> dict:
    saved = storage.load_state().get("settings", {})
    values = _defaults()
    for k, v in saved.items():
        if _option(k) is not None:
            values[k] = v
    return values


def validate_value(opt: dict, value):
    t = opt["type"]
    if t == "bool":
        if not isinstance(value, bool):
            raise ValueError(f"{opt['key']}: booléen attendu")
        return value
    if t == "int":
        value = int(value)
        if "min" in opt and value < opt["min"]:
            raise ValueError(f"{opt['key']}: minimum {opt['min']}")
        if "max" in opt and value > opt["max"]:
            raise ValueError(f"{opt['key']}: maximum {opt['max']}")
        return value
    if t == "str":
        return str(value)
    if t == "select":
        if value not in opt["choices"]:
            raise ValueError(f"{opt['key']}: {value!r} non parmi {opt['choices']}")
        return value
    if t == "list":
        if isinstance(value, str):
            value = [x.strip() for x in value.split(",") if x.strip()]
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            raise ValueError(f"{opt['key']}: liste de chaînes attendue")
        return value
    raise ValueError(f"{opt['key']}: type inconnu {t!r}")


def update_settings(patch: dict) -> dict:
    state = storage.load_state()
    saved = state.get("settings", {})
    for key, value in patch.items():
        opt = _option(key)
        if opt is None:
            raise KeyError(f"option inconnue: {key}")
        saved[key] = validate_value(opt, value)
    state["settings"] = saved
    storage.save_state(state)
    return get_settings()


def reset_settings() -> dict:
    state = storage.load_state()
    state["settings"] = {}
    storage.save_state(state)
    return get_settings()
