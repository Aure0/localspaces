# Page Options (`/options.html`)

Page dédiée, **catégorisée**, accessible depuis la barre du haut (« ⚙ Options »).
Les réglages sont validés côté serveur, enregistrés localement dans
`~/.localspaces/state.json` et appliqués immédiatement (thème, densité, terminal…).
Rien n'est envoyé sur le réseau.

API : `GET /api/settings` (schéma + valeurs), `PUT /api/settings` (patch partiel, 400 si invalide).

## Catégories et options

### Général
| Option | Type | Défaut | Effet |
|---|---|---|---|
| `open_browser_on_start` | bool | `false` | ouvre le navigateur au démarrage |
| `language` | select (`fr`) | `fr` | langue de l'interface (autres à venir) |

### Apparence
| Option | Type | Défaut | Effet |
|---|---|---|---|
| `theme` | select `dark`/`light`/`auto` | `dark` | thème sombre, clair ou système, appliqué en direct |
| `density` | select `comfortable`/`compact` | `comfortable` | densité des cartes |
| `terminal_height` | int 120–800 | `260` | hauteur initiale du terminal de logs |
| `autoscroll_logs` | bool | `true` | auto-défilement du terminal |

### Installation
| Option | Type | Défaut | Effet |
|---|---|---|---|
| `default_step_timeout` | int 60–86400 s | `1800` | timeout par défaut des étapes (hors timeout propre à l'étape) |
| `repair_max_retries` | int 0–10 | `3` | plafond de tentatives après réparation |
| `auto_install_missing_tools` | bool | `true` | installe auto git/ffmpeg/espeak-ng/Python compatible via winget |
| `force_cpu` | bool | `false` | force la variante CPU de PyTorch même avec un GPU |
| `full_git_clone` | bool | `false` | clone git complet (sans `--depth 1`) |
| `http_proxy` / `https_proxy` | str | vide | proxy transmis à pip et aux téléchargements |
| `hf_endpoint` | str | vide | miroir Hugging Face (ex: `https://hf-mirror.com`) |

### Lancement
| Option | Type | Défaut | Effet |
|---|---|---|---|
| `auto_start_projects` | liste d'ids | `[]` | projets démarrés automatiquement au démarrage s'ils sont installés |
| `open_on_start` | bool | `false` | ouvre le navigateur quand un projet passe « en cours » |
| `close_projects_on_exit` | bool | `true` | arrête proprement les projets à la fermeture du serveur |
| `healthcheck_timeout` | int 30–3600 s | `180` | délai du healthcheck de lancement |

### Logs
| Option | Type | Défaut | Effet |
|---|---|---|---|
| `log_min_level` | select `info`/`warn`/`error` | `info` | filtre le flux SSE affiché |
| `log_timestamps` | bool | `true` | horodatages dans le terminal |
| `log_history_lines` | int 100–20000 | `2000` | anneaux de logs en mémoire (rejoués aux clients SSE) |
| `log_to_file` | bool | `true` | écrit `~/.localspaces/logs/app.log` (redémarrage requis) |

### Système
| Option | Type | Défaut | Effet |
|---|---|---|---|
| `show_compat_warnings` | bool | `true` | avertissements ⚠ RAM/disque/GPU sur les cartes |
| `system_refresh_seconds` | int 10–600 s | `60` | cache de détection système (`GET /api/system`) |

### Avancé
| Option | Type | Défaut | Effet |
|---|---|---|---|
| `allow_remote` | bool | `false` | **Dangereux** : équivalent à `LOCALSPACES_ALLOW_REMOTE=1` (écoute non locale). Redémarrage requis. Ne jamais exposer l'API au réseau. |

## Zone dangereuse (boutons, avec confirmation)

- **Tout désinstaller** : `POST /api/admin/reset {"scope": "projects"}` — arrête tout et supprime `~/.localspaces/projects/*`.
- **Vider les logs** : `{"scope": "logs"}` — vide les anneaux mémoire et `app.log`.
- **Réinitialiser les réglages** : `{"scope": "settings"}` — retour aux valeurs par défaut.
