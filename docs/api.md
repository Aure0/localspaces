# Référence API

Base : `http://127.0.0.1:8787` (boucle locale uniquement, voir [security.md](security.md)).
Toutes les réponses sont en JSON sauf la page `/` et le flux SSE.

## Endpoints

| Méthode | Chemin | Description | Paramètres |
|---|---|---|---|
| GET | `/api/health` | Sonde de vie | — |
| GET | `/api/system` | Spécifications détectées (cache 60 s) | `refresh=true` pour forcer la re-détection |
| GET | `/api/catalog` | Projets (infos publiques) + catégories + état (installé / running / url) | — |
| GET | `/api/projects/{id}` | Détail d'un projet (étapes résolues, run, état) | — |
| POST | `/api/projects/{id}/install` | Démarre l'installation (job). Réponse : `{job_id}` ; `{already_installed: true}` si déjà installé ; `{already_running: true}` si un job est en cours | — |
| POST | `/api/projects/{id}/start` | Lance le projet (processus + healthcheck). `409` si non installé, `500` si port indisponible ou commande introuvable | — |
| POST | `/api/projects/{id}/stop` | Arrête le projet (arbre de processus) | — |
| POST | `/api/projects/{id}/update` | **Mise à jour propre** sans réinstaller : arrête le projet s'il tourne, applique les étapes de mise à jour dérivées, le redémarre s'il tournait. `409` si non installé | — |
| GET | `/api/projects/{id}/update/check` | Compare le HEAD local du clone git avec `git ls-remote` : `{update_available, local, remote}` (`null` si pas de dépôt git) | — |
| DELETE | `/api/projects/{id}` | Arrête + supprime `~/.localspaces/projects/{id}` + état | — |
| GET | `/api/projects/{id}/logs` | Historique des logs du projet (fusion `install:` + `project:`) | `limit` (défaut 500), `source` |
| GET | `/api/jobs/{job_id}` | État d'un job d'installation (étapes : pending/running/success/error/skipped) | — |
| GET | `/api/logs/stream` | **Flux SSE** des logs en direct (filtré par `log_min_level`) | `source` (`all`, `app`, `project:{id}`, `install:{id}`, `update:{id}`), `tail` (historique renvoyé d'abord, défaut 200) |
| GET | `/api/settings` | Schéma des options (catégories) + valeurs actuelles | — |
| PUT | `/api/settings` | Met à jour des options (validation serveur, `400` si invalide) | corps JSON partiel, ex: `{"theme": "light"}` |
| POST | `/api/admin/reset` | Action irréversible : `{"scope": "projects" | "logs" | "settings"}` | — |

## Flux SSE `GET /api/logs/stream`

Chaque événement est une ligne `data: <json>` :

```json
{"ts": 1796078285.69, "source": "project:comfyui", "level": "info", "message": "..."}
```

- `level` : `info` | `success` | `warn` | `error`
- lignes `: ping` toutes les 15 s (keep-alive)
- reconnexion automatique côté client (EventSource)

Exemple (navigateur) :

```js
const es = new EventSource("/api/logs/stream?source=all&tail=200");
es.onmessage = (e) => console.log(JSON.parse(e.data));
```

## Codes d'erreur

| Code | Cas |
|---|---|
| 404 | projet ou job inconnu |
| 409 | lancement d'un projet non installé |
| 500 | échec de lancement (port occupé persistant, commande introuvable) avec message détaillé |
