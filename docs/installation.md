# Installation de LocalSpaces

## Prérequis

| Composant | Requis | Détecté automatiquement | Si absent |
|---|---|---|---|
| Python | ≥ 3.10 | `python --version` / `python3 --version` | [python.org](https://www.python.org/downloads/) (Windows : cochez « Add python.exe to PATH ») |
| pip | oui (livré avec Python) | `pip --version` | `python -m ensurepip --upgrade` |
| git | recommandé | `git --version` | installé automatiquement via winget (Windows) ou à installer manuellement : `winget install Git.Git`, `sudo apt install git`, `brew install git` |
| 8 Go de RAM libres | recommandé | `GET /api/system` | l'interface affiche un avertissement ⚠ sur les cartes concernées |
| Espace disque | selon le projet (indiqué sur chaque carte) | `GET /api/system` | avertissement ⚠ sur la carte |
| GPU NVIDIA + CUDA | optionnel | `nvidia-smi`, `nvcc --version` | bascule **automatique** sur la variante CPU de PyTorch (plus lent) |
| Docker | uniquement pour AnythingLLM | `docker --version` | voir [troubleshooting.md](troubleshooting.md#docker-indisponible) |

Aucun compte, aucune clé API, aucune connexion à un service tiers n'est requis pour faire
fonctionner LocalSpaces lui-même.

## Installation

```bash
git clone https://github.com/Aure0/localspaces.git
cd localspaces
pip install -r requirements.txt
```

Pour le développement (tests) :

```bash
pip install -r requirements-dev.txt
pytest
```

## Premier lancement

```bash
python run.py
```

Puis ouvrez **http://127.0.0.1:8787** dans votre navigateur.

Options :

```bash
python run.py --port 9000     # changer le port (8787 par défaut)
python run.py --open          # ouvre le navigateur automatiquement
python run.py --version       # affiche la version
```

Par défaut, LocalSpaces n'écoute que sur `127.0.0.1` (voir [security.md](security.md)).

## Variables d'environnement

| Variable | Défaut | Rôle |
|---|---|---|
| `LOCALSPACES_HOME` | `~/.localspaces` | Dossier de données (état, venvs, modèles, logs). **Ne le changez pas après avoir installé des projets** : les environnements virtuels contiennent des chemins absolus et deviendraient invalides (réinstallez les projets concernés). |
| `LOCALSPACES_PORT` | `8787` | Port du serveur (équivalent à `--port`) |
| `LOCALSPACES_HOST` | `127.0.0.1` | Adresse d'écoute (équivalent à `--host`) |
| `LOCALSPACES_ALLOW_REMOTE` | non défini | `1` = autorise une écoute non locale (déconseillé, voir [security.md](security.md)) |
| `HTTP_PROXY` / `HTTPS_PROXY` | — | Proxy éventuel, utilisé automatiquement par pip et les téléchargements |

## Structure des données (`~/.localspaces`)

```
~/.localspaces/
├── state.json              # projets installés + réglages
├── logs/
│   └── app.log             # journal de l'application (fichier)
└── projects/
    └── <id-du-projet>/
        ├── src/            # clone du dépôt upstream (git_clone)
        ├── venv/           # environnement virtuel Python
        ├── models/         # poids / modèles téléchargés
        └── ...             # données propres au projet
```

## Ports utilisés

| Service | Port |
|---|---|
| LocalSpaces (interface) | **8787** |
| Ollama | 11434 |
| ComfyUI | 8188 |
| RVC WebUI | 7865 |
| AnythingLLM | 3001 |
| Démos (whisper, kokoro, xtts, yolo, llava, musicgen) | 8101–8107 |

En cas de conflit, le lanceur tente automatiquement de libérer le port
(voir [repair.md](repair.md#action-free_port)) ; vous pouvez aussi modifier le port
dans la fiche du projet (`catalog/projects/<id>.json`, champ `run.port`).

## Installation d'un projet ML/AI depuis l'interface

1. Ouvrez http://127.0.0.1:8787
2. Cliquez sur **Installer** sur la carte du projet
3. Suivez la progression dans le **terminal de logs** (en bas de page)
4. Une fois installé, cliquez sur **▶ Lancer**, puis **Ouvrir ↗**

Le détail des étapes exécutées (et des réparations appliquées) est dans
[catalog.md](catalog.md) et [repair.md](repair.md).

## Mettre à jour un projet installé (sans réinstaller)

Sur la carte d'un projet installé, cliquez sur **⟳ Mettre à jour** :

1. Si le projet tourne, il est arrêté proprement.
2. Seules les étapes utiles sont rejouées : `git pull --ff-only` du dépôt,
   `pip install -U` des dépendances, `winget upgrade`, modèles (cache Hugging Face réutilisé).
3. Si le projet tournait, il est **redémarré automatiquement** après une mise à jour réussie.

Un badge **⟳ MAJ dispo** apparaît sur la carte lorsque le dépôt amont a de nouveaux commits
(vérification via `git ls-remote`, rafraîchie toutes les 60 s). Détails :
[architecture.md](architecture.md#flux-de-mise-à-jour-dun-projet-installé) et [api.md](api.md).

