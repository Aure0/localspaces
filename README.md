# ◈ LocalSpaces

Un **Hugging Face Spaces open source et 100 % local** : LocalSpaces détecte automatiquement les
spécifications de votre machine (OS, version, CPU, RAM, GPU/CUDA, disque, Python, outils), puis
**télécharge, installe et lance** des projets open source de machine learning et d'IA — le tout
depuis une interface web locale esthétique, accompagnée d'un **terminal de logs en direct**
(application + projets en cours d'exécution).

> Référence d'inspiration : la partie *Machine Learning / IA* de **Visions of Chaos**.
> Aucun service externe n'est requis : tout tourne sur `127.0.0.1`.

## Démarrage rapide

```bash
pip install -r requirements.txt
python run.py            # puis ouvrir http://127.0.0.1:8787
```

Options : `--host`, `--port`, `--open` (ouverture auto du navigateur).
Variables d'environnement : `LOCALSPACES_HOME` (dossier de données, défaut `~/.localspaces`),
`LOCALSPACES_PORT`, `LOCALSPACES_HOST`.

L'application refuse de s'exposer sur autre chose que `127.0.0.1`/`localhost` (sécurité by design).

## Les 10 premiers projets du catalogue

| Projet | Catégorie | Ce que ça fait |
|---|---|---|
| 🦙 Ollama | LLM & Chat | LLM locaux (Llama, Mistral…) via API |
| 🎨 ComfyUI | Images | Génération d'images Stable Diffusion |
| 🎙️ faster-whisper | Audio & Voix | Transcription audio (speech-to-text) |
| 🗣️ Kokoro TTS | Audio & Voix | Synthèse vocale légère (82 M params) |
| 🎭 XTTS v2 | Audio & Voix | TTS multilingue + clonage de voix |
| 🔄 RVC | Audio & Voix | Conversion de voix |
| 👁️ YOLOv11 | Vision | Détection / segmentation d'objets |
| 🖼️ LLaVA | Vision | Vision-langage (images + texte, via Ollama) |
| 📚 AnythingLLM | Documents & RAG | Chatbot RAG sur vos documents |
| 🎵 MusicGen | Musique | Génération de musique par prompt |

## Architecture

```
run.py                  point d'entrée (uvicorn, boucle locale uniquement)
app/
  main.py               API FastAPI + flux SSE des logs + fichiers statiques
  system.py             détection auto : OS/version, CPU, RAM, GPU (NVIDIA/AMD/Apple), disque, Python, git/docker…
  catalog.py            chargement/validation du catalogue JSON
  template.py           résolution des variables {home}, {venv}, {venv_python}, {src}…
  steps.py              exécuteurs d'étapes : venv, git_clone, pip_install, winget, download, hf_download…
  repair.py             règles de réparation auto (git manquant, CUDA indisponible → torch CPU, port occupé…)
  installer.py          gestionnaire de jobs d'installation (étapes + retries + repli + étapes optionnelles)
  runner.py             lancement/arrêt des processus, healthcheck, libération de port, logs streamés
  logs.py               bus de logs (anneaux + abonnés SSE)
  storage.py            état persistant (~/.localspaces/state.json)
catalog/projects/       une fiche JSON par projet (10 fiches)
demos/                  mini-serveurs locaux lancés pour les projets "bibliothèque"
static/                 interface web (HTML/CSS/JS vanilla, thème sombre)
tests/                  tests pytest (aucun accès réseau requis)
```

## Ajouter un projet au catalogue

Créez `catalog/projects/mon-projet.json` :

```json
{
  "id": "mon-projet",
  "name": "Mon Projet",
  "category": "LLM & Chat",
  "description": "…",
  "icon": "🚀",
  "upstream": "https://github.com/…",
  "tags": ["exemple"],
  "min_ram_gb": 8,
  "min_disk_gb": 5,
  "gpu_recommended": true,
  "install": {
    "steps": [
      { "id": "clone", "type": "git_clone", "url": "https://github.com/…", "dest": "{src}" },
      { "id": "venv",  "type": "venv", "path": "{venv}" },
      { "id": "deps",  "type": "pip_install", "venv": "{venv}",
        "packages": ["torch"],
        "variants": [
          { "name": "cuda", "extra_index_url": "https://download.pytorch.org/whl/cu124" },
          { "name": "cpu",  "extra_index_url": "https://download.pytorch.org/whl/cpu" }
        ] }
    ]
  },
  "run": {
    "cmd": ["{venv_python}", "main.py", "--port", "8000"],
    "cwd": "{src}",
    "port": 8000,
    "url": "http://127.0.0.1:8000",
    "healthcheck": { "url": "http://127.0.0.1:8000", "timeout_s": 120 }
  }
}
```

Types d'étapes : `venv`, `git_clone`, `pip_install` (avec `variants` CUDA→CPU), `command`,
`powershell`, `winget`, `brew`, `download`, `hf_download` (modèles Hugging Face), `script`.
Toute étape peut avoir `platform` (`windows`/`linux`/`darwin`), `optional: true`, `label`, `timeout`.

En cas d'erreur, le **moteur de réparation** (`app/repair.py`) analyse la sortie, applique une
stratégie de repli (ex : bascule sur la variante CPU de PyTorch si CUDA est indisponible,
libère un port occupé, réinstalle pip, réessaie en cas d'erreur réseau) puis relance l'étape.

## Développement

```bash
pip install -r requirements-dev.txt
pytest
```

## Sécurité

- Écoute par défaut uniquement sur `127.0.0.1` (refus de toute adresse non locale).
- Aucun compte, aucune donnée envoyée dehors : les modèles sont téléchargés depuis leurs
  sources publiques officielles (GitHub / Hugging Face) uniquement.

## Feuille de route

- [ ] Élargir le catalogue au-delà des 10 premiers projets (vidéo, 3D, agents…)
- [ ] Profils d'installation « one-click » par profil machine (CPU-only / GPU NVIDIA / Apple Silicon)
- [ ] Mises à jour automatiques des projets installés
- [ ] Paquets Windows autonomes (installateur .exe)
