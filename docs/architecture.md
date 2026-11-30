# Architecture

## Vue d'ensemble

```
Navigateur (127.0.0.1:8787)
   │  HTTP (API JSON)          ▲ SSE /api/logs/stream (logs live)
   ▼                           │
┌────────────────────────────────────────────┐
│ FastAPI  (app/main.py)                     │
│  ├── GET  /api/system      détection       │
│  ├── GET  /api/catalog     catalogue + état │
│  ├── POST /api/projects/{id}/install|start|stop │
│  ├── DELETE /api/projects/{id}             │
│  ├── GET  /api/logs/stream (SSE)           │
│  └── sert static/ (index.html, app.js, style.css) │
└───────────┬────────────────────┬───────────┘
            ▼                    ▼
   JobManager (app/installer.py)   Runner (app/runner.py)
   étapes + réparation              processus + healthcheck
   (app/steps.py, app/repair.py)    + libération de port
            │                    │
            └──────► LogBus (app/logs.py) ◄────┘
                     anneaux + abonnés SSE + app.log
```

## Composants

| Module | Responsabilité |
|---|---|
| `run.py` | Point d'entrée CLI. **Refuse toute adresse non locale** sauf `LOCALSPACES_ALLOW_REMOTE=1`. Option `--audit` : audite tout le catalogue + affiche le système (code de sortie 1 si problèmes). |
| `app/pyver.py` | Versions Python : parsing de specs type `>=3.10,<3.13`, découverte des interpréteurs (`py -0p` sur Windows, `python3.x` sur POSIX), sélection d'un interpréteur compatible, cible winget (`Python.Python.3.x`). |
| `app/settings.py` | Schéma des options (7 catégories, 25 options), validation, persistance dans `state.json`. Page `/options.html`. |
| `app/config.py` | Constantes, `home_dir()` (`LOCALSPACES_HOME` ou `~/.localspaces`), test de boucle locale. |
| `app/system.py` | Détection : OS/édition, CPU, RAM, GPU (NVIDIA/CUDA, ROCm, Apple Silicon), disque, Python/pip, outils (git, docker, winget…), admin, WSL. Résultat mis en cache 60 s (`detect_cached`), forçable via `?refresh=true`. |
| `app/catalog.py` | Charge et valide `catalog/projects/*.json` (cache par signature mtime), résout les variables `{...}`. |
| `app/template.py` | Résolution récursive des variables `{home}`, `{app_dir}`, `{project_dir}`, `{src}`, `{venv}`, `{venv_python}`. |
| `app/steps.py` | Exécuteurs d'étapes d'installation. `stream_cmd` : timeout global réel, kill du processus en cas de dépassement, sortie streamée ligne par ligne, tampon borné (2000 lignes). |
| `app/repair.py` | Règles de réparation (regex sur la sortie d'erreur → action). Voir [repair.md](repair.md). |
| `app/installer.py` | `JobManager` : exécute les étapes d'un projet en série (verrou global), applique les réparations, gère les étapes optionnelles, persiste l'état « installé ». |
| `app/runner.py` | Lance/arrête les processus (groupes de processus, `taskkill /T /F` sur Windows), healthcheck HTTP, libération de port (`netstat`/`lsof`/`fuser`/`ss`), stream des logs. |
| `app/logs.py` | `LogBus` : anneaux par source (2000 lignes), abonnés SSE, publication thread-safe (`call_soon_threadsafe`), handler `logging` vers le bus. |
| `app/storage.py` | `state.json` persistant (lecture avec cache mtime, écriture atomique tmp+rename). |
| `app/main.py` | Routes API + SSE + fichiers statiques. Au démarrage : log + détection + catalogue. À l'arrêt : tous les processus lancés sont arrêtés proprement. |
| `static/` | Interface web vanilla (HTML/CSS/JS, aucun build). |
| `demos/` | Mini-serveurs locaux (stdlib) lancés pour les projets « bibliothèque » (whisper, kokoro, xtts, yolo, llava, musicgen). |
| `catalog/projects/` | Fiches JSON des projets. Voir [catalog.md](catalog.md). |

## Flux d'installation d'un projet

1. `POST /api/projects/{id}/install` → crée un job (dédupliqué : un seul job actif par projet).
2. **Pré-check Python** : si la fiche déclare `python_requires` et que l'interpréteur courant ne convient pas,
   un interpréteur compatible est recherché (`py -0p`, `python3.x`…) et le venv est créé avec ; sur Windows,
   à défaut, `winget install Python.Python.3.x` est tenté (si `auto_install_missing_tools`). Sinon échec
   précoce avec message explicite. En cas d'erreur pip « Requires-Python / No matching distribution »,
   la règle `python_compatible` recrée le venv avec un interpréteur compatible et retente.
2. `JobManager.run_install` exécute `install.steps` puis `post_install`, une par une :
   - filtre de plateforme (`platform: windows|linux|darwin`),
   - chaque ligne de sortie est publiée sur le bus (`install:{id}`) → visible dans le terminal,
   - en cas d'échec : [moteur de réparation](repair.md) → nouvelle tentative (plafonnée par `repair_max_retries`),
   - étape `optional: true` + échec définitif → ignorée (statut `skipped`),
   - sinon le job passe à `failed` avec l'erreur.
3. Succès → `state.json` marqué installé → la carte passe à « installé ».

## Flux de mise à jour d'un projet installé (`POST /api/projects/{id}/update`)

Pas de réinstallation : seules les étapes pertinentes sont rejouées
(`app/updater.py::derive_update_steps`, ou étapes explicites si la fiche contient un bloc `update`) :

| Étape d'origine | Étape de mise à jour dérivée |
|---|---|
| `git_clone` | `git -C <src> pull --ff-only` (optionnel ; en cas de non-ff, réparation `git_reset_hard` → `fetch` + `reset --hard origin/HEAD`) |
| `pip_install` | même commande avec `-U` (upgrade) |
| `hf_download` / `download` | rejoué (cache : reprise/vérification, pas de retéléchargement complet) |
| `winget` | `winget upgrade --id …` (optionnel) |
| `brew` | `brew upgrade <package>` (optionnel) |
| `venv`, `command`, `powershell`, `script` | **ignorées** |

Si le projet tournait, il est arrêté avant la mise à jour et **redémarré automatiquement** après succès.
L'UI affiche un badge « ⟳ MAJ dispo » quand `GET /api/projects/{id}/update/check` détecte un écart
entre le HEAD local et le HEAD distant. Les logs de mise à jour utilisent la source `update:{id}`
(fusionnée avec `install:{id}` et `project:{id}` dans le filtre « Journal » du projet).

## Flux de lancement

1. `POST /api/projects/{id}/start` (refusé en 409 si non installé).
2. Le port est testé ; s'il est occupé, tentative de libération automatique.
3. `Popen` (nouveau groupe de processus) ; stdout+stderr lus dans un thread et publiés (`project:{id}`).
4. Healthcheck HTTP en arrière-plan jusqu'à `timeout_s` → statut `running`.
5. `POST /api/projects/{id}/stop` → arrêt de tout l'arbre de processus.
6. À l'arrêt du serveur, **tous** les processus lancés sont arrêtés (`stop_all`).

## Audit du catalogue

`python run.py --audit` (ou `app/catalog.py::audit_catalog()`) vérifie les 10 fiches :
types d'étapes connus, plateformes valides, variables `{...}` connues, ports uniques et cohérents
avec `run.url`/`healthcheck`, `python_requires` présent et valide pour tout projet avec étapes Python,
`min_ram_gb`/`min_disk_gb` positifs. Résultat : liste de problèmes (vide = OK), aussi couvert par les tests.

## Sources de logs

| Source | Contenu |
|---|---|
| `app` | application elle-même (démarrage, installations, arrêts…) + `logs/app.log` |
| `install:{id}` | étapes d'installation du projet `{id}` |
| `project:{id}` | sortie stdout/stderr du projet en cours d'exécution |

Le filtre `project:{id}` de l'API fusionne `install:{id}` et `project:{id}`.
