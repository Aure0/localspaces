# ◈ LocalSpaces

Un **Hugging Face Spaces open source et 100 % local** : LocalSpaces détecte automatiquement les
spécifications de votre machine (OS, version, CPU, RAM, GPU/CUDA, disque, Python, outils), puis
**télécharge, installe et lance** des projets open source de machine learning et d'IA — le tout
depuis une interface web locale esthétique, accompagnée d'un **terminal de logs en direct**
(application + projets en cours d'exécution).

> Référence d'inspiration : la partie *Machine Learning / IA* de **Visions of Chaos**.
> Aucun service externe requis : tout tourne sur `127.0.0.1`.

## Fonctionnalités

- Détection automatique des spécifications (OS/version, CPU, RAM, GPU/CUDA/ROCm/Metal, disque, Python, outils)
- Installation automatisée des projets du catalogue, avec **réparation automatique** des erreurs courantes
- Lancement/arrêt des projets avec healthcheck et **logs en direct** (terminal SSE intégré à l'interface)
- **Mise à jour propre sans réinstaller** : bouton « ⟳ Mettre à jour » (git pull, `pip -U`, `winget upgrade`, modèles en cache), badge « MAJ dispo », arrêt/redémarrage automatique
- **Page Options catégorisée** (`/options.html`, 25 options) : apparence (thème clair/sombre), installation (timeout, retries, CPU forcé, proxys, miroir HF), lancement, logs, zone dangereuse
- **Compatibilité Python gérée automatiquement** (`python_requires` par fiche + sélection d'interpréteur compatible) et **audit de tout le catalogue** : `python run.py --audit`

## 📚 Documentation

La documentation complète et maintenue à jour se trouve dans [`docs/`](docs/README.md) :

- [Installation (prérequis par OS, premier lancement, variables d'environnement)](docs/installation.md)
- [Architecture et flux](docs/architecture.md)
- [Catalogue : ajouter un projet, tous les types d'étapes d'installation](docs/catalog.md)
- [**Vérification des 10 espaces contre les sources officielles** (GitHub / PyPI / HF / winget)](docs/verification.md)
- [Moteur de réparation automatique](docs/repair.md)
- [**Troubleshooting** (symptômes → solutions)](docs/troubleshooting.md)
- [Référence API + flux SSE des logs](docs/api.md)
- [Sécurité (boucle locale uniquement)](docs/security.md)
- [Page Options (tous les réglages)](docs/options.md)
- [Développement et tests](docs/development.md)
- [CHANGELOG](docs/CHANGELOG.md)

## Démarrage rapide

```bash
pip install -r requirements.txt
python run.py            # puis ouvrir http://127.0.0.1:8787
```

Options : `--host`, `--port`, `--open`, `--version`.
Variables d'environnement : `LOCALSPACES_HOME` (données, défaut `~/.localspaces`), `LOCALSPACES_PORT`,
`LOCALSPACES_HOST`, `LOCALSPACES_ALLOW_REMOTE` (déconseillé).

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

## Architecture (résumé)

```
run.py                  point d'entrée (uvicorn, boucle locale uniquement)
app/
  main.py               API FastAPI + flux SSE des logs + statiques
  system.py             détection auto OS/CPU/RAM/GPU(CUDA,ROCm,Metal)/disque/Python/outils
  catalog.py            chargement/validation des fiches + cache + variables {home},{venv}…
  steps.py              exécuteurs d'étapes (timeout global + kill, logs streamés)
  repair.py             règles de réparation auto (git manquant, CUDA→CPU, port occupé…)
  installer.py          jobs d'installation : étapes + retries + repli + optionnelles
  runner.py             lancement/arrêt propre, healthcheck, libération de port
  logs.py               bus de logs thread-safe (anneaux + SSE + app.log)
  storage.py            state.json persistant (écriture atomique, cache mtime)
catalog/projects/       10 fiches JSON
demos/                  mini-serveurs locaux pour les projets "bibliothèque"
static/                 interface web vanilla (thème sombre)
tests/                  94 tests pytest (aucun réseau requis)
docs/                   documentation complète
```

Détails et schémas : [docs/architecture.md](docs/architecture.md).

## Développement

```bash
pip install -r requirements-dev.txt
pytest
```

## Sécurité

- Écoute par défaut uniquement sur `127.0.0.1` (refus de toute adresse non locale).
- Aucun compte, aucune donnée envoyée dehors : les modèles viennent de leurs sources
  publiques officielles (GitHub / Hugging Face). Voir [docs/security.md](docs/security.md).

## Feuille de route

- [ ] Élargir le catalogue au-delà des 10 premiers projets (vidéo, 3D, agents…)
- [ ] Profils d'installation « one-click » par profil machine (CPU-only / GPU NVIDIA / Apple Silicon)
- [ ] Mises à jour automatiques des projets installés
- [ ] Paquet Windows autonome (installateur .exe)
- [ ] CI GitHub Actions (pytest)
