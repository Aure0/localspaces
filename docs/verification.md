# Vérification systématique des 10 espaces

Dernière vérification complète : **2026-11-30** (v0.1.4).

Chaque fiche du catalogue a été vérifiée **étape par étape** contre les sources officielles
(GitHub du projet, PyPI, Hugging Face, winget, documentation). Cette page liste, par projet,
ce qui a été contrôlé et les sources utilisées. À re-vérifier à chaque évolution majeure d'un
projet amont.

Méthodologie : API JSON de PyPI (`requires_python`, dépendances), API Hugging Face (fichiers
d'un dépôt, `architectures`, `auto_model`), API GitHub (`gh api repos/.../contents/...`),
recherche winget, lecture des README/Dockerfile/compose officiels.

## 1. Ollama (`ollama`)

- Paquet winget `Ollama.Ollama` confirmé (manifest winget).
- `ollama serve` écoute par défaut sur `127.0.0.1:11434` ; la fiche force explicitement
  `OLLAMA_HOST=127.0.0.1:11434` dans `run.env` (boucle locale garantie).
- `GET http://127.0.0.1:11434/` renvoie « Ollama is running » → healthcheck OK.
- `ollama pull llama3.2` / `ollama pull llava` : modèles valides sur ollama.com/library.
- Script d'installation officiel `https://ollama.com/install.sh` (Linux/macOS).
- `/api/generate` accepte `"images": ["<base64>"]` (utilisé par la démo LLaVA).

## 2. ComfyUI (`comfyui`)

- `comfy/cli_args.py` : `--listen` (défaut 127.0.0.1) et `--port` (défaut 8188) confirmés →
  la commande `main.py --listen 127.0.0.1 --port 8188` est correcte.
- `requirements.txt` présent à la racine du dépôt.
- Dépôt HF `runwayml/stable-diffusion-v1-5` (redirection vers `stable-diffusion-v1-5/stable-diffusion-v1-5`)
  contient `v1-5-pruned-emaonly.safetensors` → `hf_download` avec `include` ciblé, `dest` =
  `{src}/models/checkpoints` (dossier attendu par ComfyUI).
- PyTorch : index `https://download.pytorch.org/whl/cu124` (CUDA) et `/whl/cpu` existants.

## 3. faster-whisper (`faster-whisper`)

- PyPI `faster-whisper` 1.2.1 : `requires_python >=3.9` (OK avec `>=3.10`), dépendance `av>=11`
  (PyAV embarque FFmpeg) → **ffmpeg externe inutile** : l'étape winget `Gyan.FFmpeg` a été
  retirée de la fiche (elle ralentissait l'installation sans raison).
- Dépôt HF `Systran/faster-whisper-small` confirmé (fichiers du modèle CTranslate2).
- La démo charge le modèle depuis le chemin local téléchargé (`{project_dir}/models/...`),
  pas depuis le hub → fonctionne hors ligne ensuite.

## 4. Kokoro TTS (`kokoro-tts`)

- PyPI `kokoro` 0.9.4 : `requires_python >=3.10,<3.13` → fiche `python_requires >=3.10,<3.13`.
- Dépendances : `misaki[en]>=0.9.4`, `soundfile`, `torch`, `espeakng-loader` (nom PyPI **valide**,
  wheels Windows incluses — `espeak-ng-loader` n'existe pas et a causé un échec corrigé en 0.1.2),
  `phonemizer-fork` existe.
- Dépôt HF `hexgrad/Kokoro-82M` confirmé : `kokoro-v1_0.pth`, `config.json`, `voices/ff_siwis.pt` ;
  `KPipeline(lang_code='f')` = français, voix `ff_siwis`, sortie 24000 Hz (démo conforme).
- winget `eSpeak-NG.eSpeak-NG` confirmé (v1.52.0) ; étape optionnelle (espeakng-loader embarque
  déjà la lib, le paquet winget reste un filet de sécurité).
- Correctif démo : le tenseur audio est converti en NumPy (`.cpu().numpy()`) avant `soundfile`.
- Correctif 0.1.4 (retour utilisateur) : `hf_download` passe par l'API `snapshot_download`
  (le module CLI `huggingface_hub.commands.huggingface_cli` n'existe plus depuis hub v1/v2 —
  erreur constatée avec `huggingface_hub` 2.5.0) ; `huggingface_hub` est installé avec `-U`.

## 5. XTTS v2 (`xtts-v2`)

- PyPI `TTS` 0.22.0 : `requires_python >=3.9.0,<3.12` → fiche corrigée en `>=3.10,<3.12`
  (était `<3.13`, ce qui laissait passer Python 3.12 puis échouait au pip).
- Nom du modèle confirmé : `tts_models/multilingual/multi-dataset/xtts_v2` ; dépôt HF
  `coqui/XTTS-v2` confirmé (pré-téléchargement en post-install).
- `tts_to_file` de XTTS v2 **exige** un échantillon de voix (`speaker_wav`) → la démo exige
  désormais `speaker_b64` avec un message d'erreur clair, et accepte `speaker_format`.
- ffmpeg (winget `Gyan.FFmpeg`, optionnel) conservé : nécessaire pour décoder les extraits de
  voix arbitraires (mp3…).

## 6. RVC (`rvc`)

Vérification approfondie du dépôt `RVC-Project/Retrieval-based-Voice-Conversion-WebUI` (main) :

- **Point d'entrée** : `infer-web.py` n'existe plus à la racine → la fiche lance désormais
  `webui.py` via `demos/rvc_run.py`.
- **Boucle locale** : `webui.py` appelle `launch(server_name="0.0.0.0", …)` en dur →
  `demos/rvc_run.py` force `server_name="127.0.0.1"` (monkeypatch de `gr.Blocks.launch`) et
  `--noautoopen`. Le port reste 7865 (`--port 7865`, défaut de `configs/config.py`).
- **Python** : le README officiel exige désormais **Python 3.12 x64** → `python_requires`
  corrigé en `>=3.12,<3.13` (était `<3.12`).
- **Dépendances** : plus de `requirements.txt` à la racine → la fiche utilise les fichiers
  officiels du dépôt via les variantes pip : `requirments_cu128_py312.txt` (CUDA, essai par
  défaut) puis `requirments_cpu_py312.txt` (repli automatique via la règle `cpu_variant`,
  désormais aussi déclenchée par « No matching distribution found for torch… »). Le paquet
  `faiss-cpu` est déjà dans ces fichiers (étape séparée supprimée).
- **Assets obligatoires** (chemins exacts du README) téléchargés depuis
  `huggingface.co/lj1995/VoiceConversionWebUI` en post-install :
  - `hubert_base/*` → `{src}/assets/hubert_base/…`
  - `rmvpe.pt` → `{src}/assets/rmvpe/rmvpe.pt`
  - `pretrained_v2/*` → `{src}/assets/pretrained_v2/` (optionnel, ~1,2 Go, modèles prêts à l'emploi)
- Sous-modules git (`RVCRealtimeVST/third_party/*`) non nécessaires à la WebUI → clone superficiel OK.
- ffmpeg (winget `Gyan.FFmpeg`, optionnel) conservé pour la conversion audio.

## 7. YOLOv11 (`yolov11`)

- Release GitHub `ultralytics/assets` tag `v8.3.0` (« New YOLO11 Models Release ») contient
  `yolov11n.pt` → URL de téléchargement de la fiche confirmée.
- `ultralytics` (PyPI) + torch (variantes cu124/cpu) ; la démo charge `YOLO(weights)` en local.

## 8. LLaVA (`llava`)

- Modèle `llava` sur ollama.com/library confirmé ; `ollama pull llava` en post-install.
- Démo : `POST /api/generate` sur Ollama avec `{"model": "llava", "images": ["<base64>"], "stream": false}`
  — format `images` confirmé par la doc Ollama. Dépendance `ollama` (client pip) + `pillow`.
- `depends_on: ["ollama"]` affiché dans l'interface.

## 9. AnythingLLM (`anythingllm`)

- `docker/docker-compose.yml` confirmé : `ports: "3001:3001"`, `build.context: ../.` →
  `docker compose -f … up -d --build` est requis (le `--build` est dans la fiche).
- `docker/.env.example` existe → la fiche crée `docker/.env` à partir de l'exemple
  (nouveau type d'étape `write_file` avec `if_missing`) si absent.
- **Boucle locale** : le compose publie `3001:3001` sur toutes les interfaces → la fiche écrit
  `docker/docker-compose.override.yml` (`127.0.0.1:3001:3001`), fusionné automatiquement par
  `docker compose`.
- `docker info` en première étape (échec clair si Docker absent) + règle de réparation
  `docker-manquant` → tentative `winget install Docker.DockerDesktop` sur Windows.

## 10. MusicGen (`musicgen`)

- Dépôt HF `facebook/musicgen-small` confirmé : `architectures: MusicgenForConditionalGeneration`,
  `auto_model: AutoModelForTextToWaveform` → la démo utilise désormais
  `AutoModelForTextToWaveform` (et non `AutoModelForCausalLM`), lit `outputs.audio_values[0]`,
  et le taux d'échantillonnage depuis `model.config.audio_encoder.sampling_rate` (32000 Hz).
- 50 tokens/s → `max_new_tokens = seconds × 50`.
- Dépendances : `transformers>=4.44`, `scipy`, `soundfile`, `sentencepiece` + torch (variantes).

## Points transversaux vérifiés

- Index PyTorch `https://download.pytorch.org/whl/cu124` et `/whl/cpu` : existent.
- IDs winget confirmés : `Ollama.Ollama`, `Gyan.FFmpeg`, `Git.Git`, `Python.Python.3.12`,
  `eSpeak-NG.eSpeak-NG`, `Docker.DockerDesktop`.
- `faiss-cpu` 1.16.0 : `requires_python >=3.10`, wheels Windows présentes.
- Ports du catalogue tous distincts (audit automatique : `python run.py --audit` → 0 problème).
- Toutes les URLs de lancement sont en `127.0.0.1` (Ollama via env, ComfyUI via `--listen`,
  RVC via `rvc_run.py`, AnythingLLM via override compose, démos via `ThreadingHTTPServer(("127.0.0.1", port))`).
- Toutes les étapes `hf_download` passent par l'API `huggingface_hub.snapshot_download`
  (stable v0.x→v2.x), jamais par le module CLI interne.

## Limites connues

- L'installation réelle des 10 projets (téléchargements de plusieurs Go) n'est pas exécutée
  dans l'environnement de développement de LocalSpaces ; la vérification est statique (sources
  officielles) + le moteur de réparation couvre les écarts constatés à l'exécution
  (voir [repair.md](repair.md) et [troubleshooting.md](troubleshooting.md)).
- Signalez toute régression constatée à l'installation : chaque cas est ajouté comme règle
  de réparation testée.
