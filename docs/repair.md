# Moteur de réparation automatique (`app/repair.py`)

Objectif : qu'une installation « passe sans erreur » dans le plus de cas réalistes possible,
avec des stratégies de repli automatiques et un journal clair des décisions prises.

## Pipeline (quand une étape échoue)

1. L'étape échoue → `StepError` avec la **sortie complète** de la commande.
2. `repair.find_rules(output)` applique chaque règle (regex, insensible à la casse) sur la sortie.
3. La **première règle applicable** est appliquée (`JobManager._apply_rule`) et journalisée :
   `🔧 Réparation appliquée (<nom de la règle>)`.
4. L'étape est **retentée** jusqu'à `1 + retry` tentatives (selon la règle).
5. Si toujours en échec :
   - étape `optional: true` → statut `skipped`, on continue ;
   - sinon → le job passe à `failed` (l'erreur complète reste dans le terminal et `app.log`).

## Règles actuelles

| Règle | Déclencheur (exemples de sortie) | Action | Retries |
|---|---|---|---|
| `git-manquant` | `'git' is not recognized`, `git: command not found` | `install_tool` : `winget install Git.Git` (Windows) ; sinon consigne d'installation manuelle | — |
| `pip-python-incompatible` | `requires a different python version`, `Requires-Python`, `No matching distribution found` | `python_compatible` : recrée le venv avec un interpréteur compatible (`python_requires` de la fiche ; winget `Python.Python.3.x` en dernier recours sur Windows). Sans effet si le venv convient déjà | 1 |
| `pip-package-inexistant` | `No matching distribution found for <pkg>` | `drop_unavailable_package` : retire le package introuvable de l'étape et retente (ex: `espeak-ng-loader` → `espeakng-loader` corrigé dans la fiche) | 2 |
| `pip-reseau` | `Could not fetch URL`, `Connection timed out`, `SSLError`, `Temporary failure in name resolution` | `retry` (les proxys `HTTP_PROXY`/`HTTPS_PROXY` sont transmis automatiquement) | 3 |
| `pip-resolveur` | `pip's dependency resolver`, `ResolutionImpossible` | `upgrade_pip` (`pip install -U pip setuptools wheel`) puis retry | 2 |
| `torch-sans-cuda` | `CUDA error`, `no kernel image is available`, `Torch not compiled with CUDA`, `No matching distribution found for torch…` | `cpu_variant` : applique la variante `cpu` de l'étape `pip_install` (index `…/whl/cpu`, ou son `requirements` — ex: RVC) | 1 |
| `ffmpeg-manquant` | `'ffmpeg' is not recognized`, `ffmpeg: command not found` | `install_tool` : `winget install Gyan.FFmpeg` (Windows) | — |
| `espeak-manquant` | `Can't find espeak`, `espeak-ng … not found` | `install_tool` : `winget install eSpeak-NG.eSpeak-NG` (Windows) | — |
| `hf-hub-ancien` | `No module named 'huggingface_hub.commands'` (CLI interne supprimée en v1/v2) | `pip_upgrade_package` : `pip install -U huggingface_hub` dans le venv, puis retry | 1 |
| `docker-manquant` | `'docker' is not recognized`, `Cannot connect to the Docker daemon` | `install_tool` : `winget install Docker.DockerDesktop` (Windows) ; sinon consigne | — |
| `port-occupe` | `address already in use`, `Errno 10048`, `EADDRINUSE` | `free_port` : tue les processus écoutant sur `run.port` | 1 |
| `git-pull-non-ff` | `Not possible to fast-forward`, `non-fast-forward` | `git_reset_hard` : `git fetch` + `reset --hard origin/HEAD` puis retry | 1 |
| `venv-casse` | `ensurepip`, `venv creation failed`, `No module named pip` | `recreate_venv` : supprime et recrée le venv | 1 |
| `memoire-insuffisante` | `Cannot allocate memory`, `MemoryError`, `CUDA out of memory` | `log_only` : conseille un modèle plus petit (pas de retry) | 0 |

## Actions disponibles

| Action | Implémentation | Où |
|---|---|---|
| `retry` | simple nouvelle tentative (avec backoff implicite via le délai de la règle) | `installer.py` |
| `upgrade_pip` | `pip install -U pip setuptools wheel` dans le venv concerné | `installer.py` |
| `pip_upgrade_package` | `pip install -U <package>` (champ `package` de la règle) dans le venv concerné | `installer.py` |
| `cpu_variant` | remplace les champs de l'étape par ceux de la variante `cpu` déclarée dans `variants` | `installer.py` |
| `recreate_venv` | `rm -rf` du venv puis recréation à la tentative suivante | `installer.py` |
| `install_tool` | winget sur Windows (`Git.Git`, `Gyan.FFmpeg`, `eSpeak-NG.eSpeak-NG`, `Docker.DockerDesktop`) ; consigne sinon | `installer.py` |
| `free_port` | `netstat -ano` + `taskkill /T /F` (Windows) ; `lsof`/`fuser`/`ss` + `kill` (POSIX) | `runner.free_port` |
| `log_only` | publie un conseil dans le terminal, n'échoue pas | `installer.py` |

## Ajouter une règle

Dans `app/repair.py`, ajoutez un dictionnaire à `RULES` :

```python
{
    "name": "mon-cas",
    "pattern": r"mon message d'erreur caractéristique",
    "action": "retry",      # ou une action existante / à implémenter dans _apply_rule
    "retry": 2,
}
```

Si l'action est nouvelle, implémentez-la dans `JobManager._apply_rule` (`app/installer.py`).
Ajoutez un test dans `tests/test_repair.py`.

## Limitations connues

- Les règles sont des regex sur la sortie texte : un message d'erreur inédit ne déclenchera
  aucune réparation (l'échec est alors journalisé clairement, l'étape optionnelle est sautée si marquée `optional`).
- `free_port` tue **tout** processus écoutant sur le port configuré : ne réutilisez pas un port
  partagé avec une autre application de votre machine.
