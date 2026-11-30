# Développement

## Lancer les tests

```bash
pip install -r requirements-dev.txt
pytest            # 41 tests, aucun accès réseau requis
```

Les tests couvrent : catalogue (10 fiches valides), détection système, règles de réparation,
résolution de variables, bus de logs, exécution d'étapes (succès, échec, timeout, commande chaîne),
persistance d'état, API (health, system, catalog, logs, SSE), installateur (succès, échec optionnel
sauté, échec dur), lanceur (start + healthcheck + stop, commande invalide).

## Conventions

- Identifiants de code en **anglais**, textes exposés à l'utilisateur (UI, logs) en **français**.
- **Aucun commentaire** dans le code : le code doit se lire seul (noms explicites).
- Pas de dépendance ajoutée sans justification (dépendances runtime : `fastapi`, `uvicorn` uniquement ;
  tout le reste est stdlib).
- Fiches du catalogue en JSON strict (pas de commentaires possibles).

## Arborescence

```
run.py                  CLI (uvicorn, garde-fou boucle locale)
app/                    backend (voir docs/architecture.md)
catalog/projects/       fiches JSON (10 projets)
demos/                  mini-serveurs stdlib pour projets "bibliothèque"
static/                 frontend vanilla (index.html, style.css, app.js)
tests/                  pytest
docs/                   cette documentation
```

## Ajouter un projet au catalogue

1. Créez `catalog/projects/mon-projet.json` (voir [catalog.md](catalog.md) pour le format complet).
2. Ajoutez un test si besoin dans `tests/test_catalog.py` (le test générique valide déjà la fiche).
3. `pytest` puis testez manuellement : `python run.py` → Installer → Lancer.

## Ajouter une règle de réparation

1. Ajoutez la règle dans `app/repair.py` (`RULES`).
2. Si l'action est nouvelle, implémentez-la dans `JobManager._apply_rule` (`app/installer.py`).
3. Ajoutez un test dans `tests/test_repair.py`.

## Ajouter un test

- Un fichier par module dans `tests/` ; fixture `conftest.py` isole `LOCALSPACES_HOME` (tmp) pour chaque test.
- Aucun test ne doit nécessiter le réseau.

## Processus de livraison

- Branche de travail : `vibe/<sujet>-7746a0`, PR **draft** vers `main` sur `Aure0/localspaces`.
- Commit : message concis à l'impératif, un commit par unité de travail.
- Mettre à jour `docs/CHANGELOG.md` à chaque évolution notable.
