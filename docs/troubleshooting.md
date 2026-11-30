# Troubleshooting (dépannage)

Commencez toujours par le **terminal de logs** en bas de l'interface (filtre par projet),
complété par le fichier `~/.localspaces/logs/app.log`.

## Installation

### « Commande introuvable » au lancement d'un projet
- **Cause** : le projet n'est pas installé, ou l'exécutable n'est pas dans le PATH.
- **Solution** : cliquez d'abord sur **Installer** (le bouton **Lancer** est désactivé tant que
  le projet n'est pas installé — l'API renvoie `409`). Sur Windows, relancez votre terminal
  après une installation winget (PATH non rafraîchi).

### `Erreur interne: ...` / `unsupported operand type(s) for /: 'str' and 'str'`
- **Cause** : bug interne d'une étape (ex. résolution du chemin Python du venv — corrigé en 0.1.1).
- **Comportement** : l'erreur est journalisée dans le terminal, le moteur de réparation tente une
  stratégie, puis le job échoue proprement (ou l'étape est sautée si `optional`).
- **Solution** : mettez à jour LocalSpaces (`git pull`), **Réinstaller** le projet. Si le message
  persiste, copiez la ligne d'erreur du terminal dans une issue.

### Dépendances natives manquantes sur Windows (ffmpeg, espeak-ng)
- ffmpeg (décodage/conversion audio) et espeak-ng (phonémisation TTS) sont installés
  **automatiquement et optionnellement** via winget dans les fiches concernées
  (faster-whisper, Kokoro, XTTS v2, RVC). En cas d'échec, les règles `ffmpeg-manquant` /
  `espeak-manquant` tentent `winget install Gyan.FFmpeg` / `eSpeak-NG.eSpeak-NG`.
- **Manuel** : `winget install Gyan.FFmpeg` / `winget install eSpeak-NG.eSpeak-NG`, puis relancez
  votre terminal (PATH) et réinstallez le projet.

### L'installation échoue sur `git clone`
- **Cause** : git absent ou dépôt injoignable.
- **Auto** : règle `git-manquant` → `winget install Git.Git` sur Windows.
- **Manuel** : installez git (`sudo apt install git`, `brew install git`, installeur officiel),
  puis **Réinstaller**. Vérifiez votre proxy (`HTTP_PROXY`/`HTTPS_PROXY`) en cas d'erreur réseau.

### `No matching distribution found` / `Requires-Python ... <3.13` (ex: kokoro sur Python 3.13)
- **Cause** : le paquet requiert une version de Python incompatible avec celle du venv
  (ex: `kokoro>=0.9.4` exige `>=3.10,<3.13`).
- **Auto** : la fiche déclare `python_requires` → pré-check avant install ; si l'interpréteur courant est
  incompatible, LocalSpaces **cherche un autre interpréteur** (`py -0p` / `python3.x`) et crée le venv avec ;
  sur Windows, à défaut, `winget install Python.Python.3.12` (ou la version cible) est lancé automatiquement.
  En pleine installation, la règle de réparation `python_compatible` recrée le venv avec un interpréteur
  compatible puis retente l'étape pip.
- **Manuel** : `winget install Python.Python.3.12`, ou choisissez une version de paquet compatible
  (éditez `packages` dans la fiche).
- **Vérifier tout le catalogue d'un coup** : `python run.py --audit` (0 problème = OK, code de sortie 0).

### `No matching distribution found for <package>`
- **Cause** : nom de package inexistant sur PyPI (ex corrigé : `espeak-ng-loader` → `espeakng-loader`)
  ou paquet non publié pour votre plateforme/Python.
- **Auto** : règle `drop_unavailable_package` → le package est retiré de l'étape et celle-ci est
  retentée avec les packages restants (si l'étape devient vide, elle échoue/saute selon `optional`).
  La règle `python_compatible` intervient d'abord si c'est un problème de version de Python
  (elle ne se déclenche pas si le venv convient déjà).
- **Vérification statique** : `python run.py --audit` valide la syntaxe des noms de packages de toutes les fiches.
- **Manuel** : corrigez le nom dans `catalog/projects/<id>.json` (`packages`).

### winget renvoie une erreur alors que le paquet est déjà installé
- **Auto** : `winget install` qui répond « déjà installé / aucune mise à niveau disponible »
  (code 2316632107) est désormais traité comme un **succès**, pas une erreur.

### Erreurs réseau pip (`Could not fetch URL`, `Connection timed out`, `SSLError`)
- **Auto** : 3 nouvelles tentatives (règle `pip-reseau`).
- **Manuel** : définissez `HTTPS_PROXY`, testez `pip install --index-url https://pypi.org/simple <pkg>`,
  vérifiez pare-feu/antivirus (certificats) et l'horloge système (SSL).

### `CUDA error` / `Torch not compiled with CUDA` / `no kernel image`
- **Auto** : bascule sur la variante **CPU** de PyTorch (`cpu_variant`) puis retry.
- **Manuel** : si vous avez un GPU NVIDIA, installez le pilote + CUDA toolkit ; sinon laissez
  la variante CPU (attendu, plus lent). Vérifiez avec `nvidia-smi`.

### `pip's dependency resolver` / `ResolutionImpossible`
- **Auto** : `pip`/`setuptools`/`wheel` mis à jour puis retry (règle `pip-resolveur`).
- **Manuel** : épinglez des versions compatibles dans la fiche du projet (`packages`).

### venv cassé (`ensurepip`, `No module named pip`)
- **Auto** : le venv est supprimé et recréé (règle `venv-casse`).
- **Manuel** : supprimez `~/.localspaces/projects/<id>/venv` puis **Réinstaller**.

### L'étape de téléchargement de modèle échoue ou est très lente
- Les modèles Hugging Face sont volumineux : c'est normal. Relancez l'installation
  (les téléchargements reprennent via le cache). En cas d'échec définitif sur une étape
  marquée `optional`, l'installation continue sans le modèle.
- Miroir possible : `HF_ENDPOINT=https://hf-mirror.com` (variable d'environnement) ou option « miroir HF ».
- **`No module named 'huggingface_hub.commands'`** : la CLI interne a été déplacée/supprimée dans
  `huggingface_hub` v1/v2. Corrigé depuis la v0.1.4 : l'étape `hf_download` utilise l'API Python
  `snapshot_download` (stable) au lieu du module CLI. Sur un ancien venv, la règle `hf-hub-ancien`
  fait `pip install -U huggingface_hub` puis retente automatiquement.

### Somme de contrôle invalide (`sha256`)
- Le fichier téléchargé est corrompu : supprimez `~/.localspaces/projects/<id>/…` concerné et réinstallez.

## Lancement

### `409 Installez d'abord le projet`
- Cliquez sur **Installer** avant **Lancer**.

### Le port est occupé (`Errno 10048` / `address already in use`)
- **Auto** : libération du port (règle `free_port`) puis relance.
- **Manuel Windows** : `netstat -ano | findstr :8188` puis `taskkill /PID <pid> /T /F`.
- **Manuel Linux/macOS** : `lsof -ti tcp:8188 | xargs kill` (ou `fuser -k 8188/tcp`, `ss -ltnp`).
- Ou changez `run.port` dans `catalog/projects/<id>.json`.

### Le statut reste « démarrage… »
- Le healthcheck n'a pas répondu dans le délai (`healthcheck.timeout_s`). Au premier lancement,
  le chargement d'un modèle peut être long : **attendez**, ou augmentez `timeout_s` dans la fiche.
- Vérifiez dans le terminal que le service écoute bien sur le port prévu.

### Processus « fantôme » après arrêt
- Le lanceur tue tout l'arbre de processus (`taskkill /T /F` / `killpg`). À l'arrêt du serveur,
  tous les projets lancés sont arrêtés automatiquement.
- **Manuel** : Windows `taskkill /PID <pid> /T /F` ; POSIX `kill <pid>` (voir `ps aux | grep <id>`).

### Deux instances de LocalSpaces
- Le port 8787 est pris : lancez `python run.py --port 9000`.

## Machine / performances

### Avertissement ⚠ RAM ou disque sur une carte
- La machine détectée est sous `min_ram_gb` / `min_disk_gb` : choisissez un modèle plus petit
  (ex: `llama3.2` plutôt que `llama3.1:70b`) ou libérez de l'espace.

### « CUDA out of memory » / `Cannot allocate memory`
- Règle `memoire-insuffisante` : conseil journalisé. Utilisez un modèle plus petit,
  fermez les autres applications, ou restez en CPU.

### `LOCALSPACES_HOME` changé après des installations
- Les venvs embarquent des chemins absolus : **réinstallez** les projets concernés
  (bouton **Réinstaller** / **Désinstaller** puis **Installer**).

## Windows

- **Droits administrateur** : requis pour winget et certaines installations dans `Program Files`.
  Clic droit sur le terminal → « Exécuter en tant qu'administrateur ».
- **ExecutionPolicy** : les scripts PowerShell lancés utilisent déjà `-ExecutionPolicy Bypass`.
- **WSL** : détecté automatiquement (`os.wsl`). Les projets s'installent dans le système de
  fichiers WSL ; le GPU NVIDIA fonctionne via `nvidia-smi` sous WSL2.

## AnythingLLM / Docker

### `docker` introuvable
- Installez Docker Desktop (Windows/macOS) ou le moteur Docker (Linux), redémarrez, puis
  **Réinstaller** AnythingLLM. Le lancement utilise `docker compose up -d --build`.

## Diagnostic général

```bash
# L'application répond-elle ?
python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8787/api/health').read())"

# Spécifications détectées
python -c "import urllib.request,json; d=json.load(urllib.request.urlopen('http://127.0.0.1:8787/api/system?refresh=true')); print(d['os'], d['ram'], d['gpus'])"

# Journal fichier de l'application
tail -f ~/.localspaces/logs/app.log

# État installé ou non
cat ~/.localspaces/state.json

# Processus encore actifs après arrêt
ps aux | grep -E "ollama|comfyui|infer-web"        # Linux/macOS
netstat -ano | findstr LISTENING                     # Windows
```

## Réinstallation propre d'un projet

1. **Arrêter** le projet s'il tourne.
2. **Désinstaller** (supprime `~/.localspaces/projects/<id>` et l'état).
3. **Installer** à nouveau.

Manuellement : `rm -rf ~/.localspaces/projects/<id>` (POSIX) / `rmdir /s /q %USERPROFILE%\.localspaces\projects\<id>` (Windows).
