# Catalogue des projets (`catalog/projects/*.json`)

Chaque projet est décrit par une fiche JSON. Le catalogue est rechargé automatiquement
si un fichier change (cache basé sur les dates de modification).

## Champs d'une fiche

| Champ | Requis | Description |
|---|---|---|
| `id` | oui | `[a-z0-9-]+`, unique. Sert de nom de dossier dans `~/.localspaces/projects/` |
| `name` | oui | Nom affiché |
| `category` | oui | Catégorie affichée dans la barre latérale (ex: `LLM & Chat`, `Images`, `Audio & Voix`, `Vision`, `Musique`, `Documents & RAG`) |
| `description` | oui | Texte de la carte |
| `icon` | oui | Emoji de la carte |
| `upstream` | non | URL du dépôt officiel (lien « ↗ source ») |
| `docs` | non | URL de documentation |
| `tags` | non | Mots-clés (recherche) |
| `python_requires` | recommandé si étapes Python | Spec type `>=3.10,<3.13` (PEP 440 simplifié). Pré-check avant install : si l'interpréteur courant ne convient pas, un interpréteur compatible est recherché (`py -0p` Windows, `python3.x` POSIX) et le venv créé avec ; sur Windows, `winget install Python.Python.3.x` est tenté en dernier recours. Ex: Kokoro TTS → `>=3.10,<3.13` car `kokoro>=0.9.4` ne supporte pas Python 3.13. |
| `min_ram_gb` / `min_disk_gb` | non | Affiche ⚠ si la machine détectée est sous le seuil |
| `gpu_recommended` | non | ⚠ si aucun GPU (NVIDIA/ROCm/Metal) détecté |
| `depends_on` | non | liste d'`id` de projets requis (ex: LLaVA → `["ollama"]`) |
| `install.steps` | oui | liste d'étapes (voir ci-dessous) |
| `post_install` | non | étapes exécutées après `install.steps` (souvent téléchargement de modèles) |
| `update` | non | bloc optionnel `{"steps": [...]}` pour **surcharger** les étapes de mise à jour ; sinon elles sont dérivées automatiquement (voir [architecture.md](architecture.md#flux-de-mise-à-jour-dun-projet-installé)) |
| `run` | oui | définition du lancement (voir ci-dessous) |

## Variables disponibles (résolues partout dans la fiche)

| Variable | Valeur |
|---|---|
| `{home}` | `~/.localspaces` (ou `LOCALSPACES_HOME`) |
| `{app_dir}` | dossier d'installation de LocalSpaces (contient `demos/`) |
| `{project_dir}` | `{home}/projects/<id>` |
| `{src}` | `{project_dir}/src` |
| `{venv}` | `{project_dir}/venv` |
| `{venv_python}` | binaire Python du venv (`venv/Scripts/python.exe` sur Windows, `venv/bin/python` sinon) |

## Types d'étapes (`install.steps[]` et `post_install[]`)

Champs communs à toutes les étapes : `id` (identifiant), `label` (affiché dans le terminal),
`platform` (`windows` / `linux` / `darwin` / `any` — l'étape est ignorée sinon),
`optional` (`true` = un échec définitif ne bloque pas l'installation), `timeout` (secondes, défaut 1800).

| `type` | Champs spécifiques | Effet |
|---|---|---|
| `venv` | `path` | `python -m venv <path>` (ignoré si déjà créé) |
| `git_clone` | `url`, `dest` | `git clone --depth 1` ou `git pull --ff-only` si le dépôt existe déjà |
| `pip_install` | `venv`, `packages` (liste) et/ou `requirements` (fichier `-r`), `index_url`, `extra_index_url`, `variants`, `cwd`, `timeout` | `pip install` dans le venv. `variants` : liste ordonnée de variantes (ex: CUDA puis CPU) — **la première variante est appliquée par défaut** (ses champs écrasent ceux de l'étape) ; en cas d'échec lié à CUDA/torch, la variante CPU est appliquée automatiquement (voir [repair.md](repair.md)). Une variante peut contenir `requirements` (ex: RVC installe `requirments_cu128_py312.txt` puis `requirments_cpu_py312.txt`) |
| `command` | `cmd` (liste ou chaîne), `shell` (`true` pour exécution shell), `cwd`, `env`, `timeout` | exécute la commande, logs streamés |
| `powershell` | `script`, `cwd`, `timeout` | `powershell -NoProfile -ExecutionPolicy Bypass -Command <script>` (Windows) |
| `winget` | `package_id` | `winget install --id <package_id> -e --accept-…` (Windows) |
| `brew` | `package` | `brew install <package>` (macOS) |
| `download` | `url`, `dest`, `sha256` (optionnel) | télécharge un fichier (vérification d'empreinte si fournie) |
| `hf_download` | `repo_id`, `dest` (optionnel → cache Hugging Face), `include` / `exclude` (listes de motifs), `venv`, `timeout` | API Python `huggingface_hub.snapshot_download(repo_id, local_dir=…, allow_patterns=…, ignore_patterns=…)` (installe/met à jour `huggingface_hub` dans le venv ; compatible v0.x→v2.x, le module CLI `huggingface_hub.commands` ayant disparu en v1/v2). Le miroir `hf_endpoint` (options) est passé via `endpoint=` et `HF_ENDPOINT` |
| `script` | `path`, `args`, `cwd`, `venv`, `timeout` | exécute un script Python (souvent une démo de `demos/`) |
| `write_file` | `path`, `content` **ou** `from` (fichier à copier), `if_missing` (`true` = ne rien faire si le fichier existe) | écrit/copie un fichier (ex: `.env` depuis `.env.example`, `docker-compose.override.yml` pour borner un port à 127.0.0.1) |

## Bloc `run`

```json
"run": {
  "cmd": ["{venv_python}", "main.py", "--port", "8188"],
  "cwd": "{src}",
  "env": { "OPTION": "valeur" },
  "port": 8188,
  "url": "http://127.0.0.1:8188",
  "healthcheck": { "url": "http://127.0.0.1:8188", "timeout_s": 300 }
}
```

- `cmd` : commande lancée (liste recommandée). Une commande introuvable produit une erreur claire (« Commande introuvable … »).
- `port` : testé avant lancement ; s'il est occupé, libération automatique (voir [repair.md](repair.md)).
- `url` : lien « Ouvrir ↗ » quand le projet tourne.
- `healthcheck` : sonde HTTP périodique jusqu'à `timeout_s` pour passer le statut à `running`.

## Exemple complet

Voir `catalog/projects/comfyui.json` (clone + venv + torch CUDA/CPU + dépendances + modèle optionnel + lancement).

## Validation

Au démarrage, chaque fiche est validée (`app/catalog.py::validate`) : champs requis, format de l'`id`,
présence de `install.steps` et `run.cmd`, port valide. Une fiche invalide fait échouer le chargement
avec un message explicite (`<fichier>: [...]`). Les tests vérifient que les 10 fiches sont valides.
