# CHANGELOG

Toutes les évolutions notables de LocalSpaces sont consignées ici.
La documentation (`docs/`) est maintenue à jour en même temps que le code.

## [0.1.4] — 2026-11-30

### Corrigé
- **`hf_download` cassé avec `huggingface_hub` ≥ 1.x** (constaté sur Kokoro TTS, hub 2.5.0) :
  `python -m huggingface_hub.commands.huggingface_cli` n'existe plus (module CLI supprimé) →
  l'étape utilise désormais l'API Python stable `snapshot_download(repo_id, local_dir=…,
  allow_patterns=…, ignore_patterns=…, endpoint=…)` via `python -c`, avec `huggingface_hub`
  installé/mis à jour (`-U`) dans le venv. Paramètres passés en JSON (pas de problème de quoting).
- Nouvelle règle de réparation `hf-hub-ancien` (action `pip_upgrade_package`) en filet de sécurité
  pour les venvs existants équipés d'un vieux `huggingface_hub`.
- 94 tests pytest ; audit : 0 problème.

## [0.1.3] — 2026-11-30

### Corrigé (vérification systématique des 10 espaces, voir [verification.md](verification.md))
- **XTTS v2** : `TTS` 0.22.0 exige Python `<3.12` → `python_requires` corrigé en `>=3.10,<3.12`.
- **RVC** : `infer-web.py` n'existe plus → lancement via `webui.py` + `demos/rvc_run.py` qui force
  `server_name=127.0.0.1` (le dépôt amont lance en `0.0.0.0`) ; Python officiel désormais 3.12
  (`>=3.12,<3.13`) ; dépendances via les fichiers officiels du dépôt
  (`requirments_cu128_py312.txt` / `requirments_cpu_py312.txt`) ; assets obligatoires téléchargés
  depuis `lj1995/VoiceConversionWebUI` (`assets/hubert_base/*`, `assets/rmvpe/rmvpe.pt`,
  `pretrained_v2/*` en optionnel).
- **faster-whisper** : étape winget ffmpeg supprimée (PyAV `av>=11` embarque FFmpeg).
- **AnythingLLM** : création de `docker/.env` depuis `.env.example` et écriture d'un
  `docker-compose.override.yml` (`127.0.0.1:3001:3001`) pour ne pas publier le port sur le réseau local.
- **Ollama** : `OLLAMA_HOST=127.0.0.1:11434` forcé dans `run.env`.
- **MusicGen (démo)** : réécrite avec `AutoModelForTextToWaveform` (`outputs.audio_values[0]`,
  sample rate depuis `model.config.audio_encoder.sampling_rate`).
- **Kokoro (démo)** : conversion du tenseur audio en NumPy avant `soundfile` (évite l'échec sur GPU).
- **XTTS (démo)** : `speaker_b64` requis avec message clair (XTTS v2 exige une voix de référence).

### Ajouté
- Nouveau type d'étape **`write_file`** (`path`, `content` ou `from`, `if_missing`) dans `app/steps.py`.
- `pip_install` : la **première variante** (`variants[0]`) est appliquée par défaut quand l'étape
  n'a pas de `requirements`/`extra_index_url` explicite (CUDA d'abord, CPU en repli).
- Règle de réparation `docker-manquant` (`winget install Docker.DockerDesktop` sur Windows) et
  la règle `torch-sans-cuda` couvre aussi « No matching distribution found for torch… ».
- `python_requires` exposé dans l'API (`GET /api/projects/{id}` et `/api/catalog`).
- `docs/verification.md` : checklist de vérification des 10 espaces avec sources officielles.
- 92 tests pytest ; `run.py --audit` : 0 problème.

## [0.1.2] — 2026-11-30

### Corrigé
- **Kokoro TTS (Windows)** : `espeak-ng-loader` n'existe pas sur PyPI → remplacé par `espeakng-loader`
  (nom réel). Le mécanisme générique est en place : règle `drop_unavailable_package` (package pip
  introuvable → retiré de l'étape + nouvelle tentative) et garde dans `python_compatible` (ne se
  déclenche que si le venv ne convient vraiment pas).
- `winget install` sur un paquet déjà installé (code 2316632107, « aucune mise à niveau disponible »)
  est désormais traité comme un succès.
- L'audit (`run.py --audit`) valide aussi la syntaxe des noms de packages pip (PEP 508 simplifié).
- Version affichée : 0.1.2 (`app/config.py`, `pyproject.toml`).

### Ajouté
- **Page Options complète et catégorisée** (`/options.html`, 7 catégories / 25 options) :
  Général, Apparence (thème sombre/clair/auto, densité, terminal), Installation (timeout, retries,
  outils auto, CPU forcé, clone complet, proxys, miroir HF), Lancement (auto-start, ouvrir au lancement,
  fermeture propre, healthcheck), Logs (niveau min, horodatages, rétention, fichier), Système, Avancé
  (écoute non locale, dangereuse et désactivée par défaut) + zone dangereuse (tout désinstaller / vider
  les logs / réinitialiser les réglages). API `GET/PUT /api/settings`, `POST /api/admin/reset`.
- **Compatibilité Python systémique** : champ `python_requires` sur chaque fiche (ex: Kokoro/XTTS
  `>=3.10,<3.13`, RVC `<3.12`) ; pré-check avant install avec sélection automatique d'un interpréteur
  compatible (`app/pyver.py`, `py -0p` Windows / `python3.x` POSIX, winget `Python.Python.3.x` en dernier
  recours) ; règle de réparation `python_compatible` (venv recréé + retry) pour les erreurs pip
  « Requires-Python / No matching distribution found ».
- **Audit complet du catalogue** : `python run.py --audit` et `app/catalog.py::audit_catalog()`
  (types d'étapes, plateformes, variables, ports uniques/cohérents, `python_requires`, seuils RAM/disque).

### Corrigé
- Cas remonté : `kokoro>=0.9.4` + Python 3.13 → `No matching distribution found` : désormais détecté
  en amont (ou réparé) via un interpréteur compatible.

## [0.1.1] — 2026-11-30

### Corrigé
- **Bug bloquant (toutes plateformes)** : `python_for_venv` utilisait `str / str`
  (`unsupported operand type(s) for /`) → toute étape `pip_install` avec venv échouait.
  Chemin du Python de venv désormais résolu via `Path.joinpath` (`Scripts/python.exe` sur Windows,
  `bin/python` sinon), avec paramètre `platform_name` pour les tests.
- L'installateur attrape désormais **toute** exception d'une étape (pas seulement `StepError`) :
  une erreur interne ne fait plus planter le job silencieusement, elle est journalisée, passée au
  moteur de réparation, puis le job échoue proprement si l'étape n'est pas optionnelle.
- Parsing `netstat` : les ports en IPv6 (`[::]:8188`) sont aussi détectés lors de la libération de port.

### Ajouté
- **Mise à jour propre des projets installés, sans réinstallation** : bouton « ⟳ Mettre à jour »,
  étapes dérivées automatiquement (`git pull --ff-only`, `pip install -U`, `winget upgrade`,
  modèles via cache), arrêt/redémarrage automatique si le projet tournait, badge « ⟳ MAJ dispo »
  (`GET /api/projects/{id}/update/check`), endpoints `POST /api/projects/{id}/update`, logs `update:{id}`.
- Règle de réparation `git-pull-non-ff` (action `git_reset_hard` : fetch + reset sur `origin/HEAD`).
- Règles de réparation `ffmpeg-manquant` et `espeak-manquant` (winget `Gyan.FFmpeg` / `eSpeak-NG.eSpeak-NG`).
- Étapes winget **optionnelles** sur Windows dans les fiches : ffmpeg (faster-whisper, XTTS v2, RVC),
  espeak-ng (Kokoro TTS, XTTS v2).
- Tests de régression : `python_for_venv` posix/Windows, installation venv puis commande exécutée
  **dans** le venv, gestion d'erreur interne, dérivation des étapes de mise à jour, flag `pip -U`,
  nouvelles règles de réparation (60 tests au total).

## [0.1.0] — 2026-11-30

### Ajouté
- Application initiale : backend FastAPI + interface web locale (thème sombre) sur `127.0.0.1:8787`.
- Détection automatique des spécifications : OS/édition, CPU, RAM, GPU (NVIDIA/CUDA, AMD ROCm, Apple Silicon), disque, Python/pip, outils (git, docker, winget, brew…), droits admin, WSL (`app/system.py`, `GET /api/system`).
- Catalogue de **10 projets ML/AI** (`catalog/projects/`) : Ollama, ComfyUI, faster-whisper, Kokoro TTS, XTTS v2, RVC, YOLOv11, LLaVA, AnythingLLM, MusicGen.
- Moteur d'installation déclaratif (venv, git_clone, pip_install avec variantes CUDA→CPU, command, powershell, winget, brew, download, hf_download, script) avec timeout global par étape et kill propre (`app/steps.py`).
- Moteur de réparation automatique (git manquant, réseau pip, resolveur pip, CUDA→CPU, port occupé, venv cassé, mémoire) (`app/repair.py`, `app/installer.py`).
- Lanceur de processus : healthcheck HTTP, libération de port, arrêt d'arbre de processus, arrêt de tous les projets à la fermeture du serveur (`app/runner.py`).
- Terminal de logs en direct (SSE) pour l'application et chaque projet, avec historique et filtres (`app/logs.py`, `GET /api/logs/stream`).
- 7 mini-démos locales (`demos/`) pour lancer les projets bibliothèque.
- 41 tests pytest sans accès réseau.
- Documentation complète dans `docs/` (installation, architecture, catalogue, réparation, troubleshooting, API, sécurité, développement).

### Sécurité
- Écoute réservée à la boucle locale ; exposition non locale refusée sauf `LOCALSPACES_ALLOW_REMOTE=1`.
