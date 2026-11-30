# Documentation LocalSpaces

Cette documentation est **vivante** : elle est mise à jour à chaque évolution du projet.
Consultez [CHANGELOG.md](CHANGELOG.md) pour l'historique des versions.

## Sommaire

| Document | Contenu |
|---|---|
| [installation.md](installation.md) | Prérequis par OS, installation de LocalSpaces, premier lancement, variables d'environnement, ports, données locales |
| [architecture.md](architecture.md) | Composants, flux d'installation / de lancement / de logs, arborescence des dossiers |
| [catalog.md](catalog.md) | Format des fiches projet JSON, variables, **tous les types d'étapes d'installation**, validation |
| [verification.md](verification.md) | **Vérification systématique des 10 espaces** contre GitHub / PyPI / Hugging Face / winget (sources citées, par projet) |
| [repair.md](repair.md) | Moteur de réparation automatique : pipeline, règles et actions, comment en ajouter |
| [troubleshooting.md](troubleshooting.md) | **Guide de dépannage** : symptômes → cause → solution, commandes de diagnostic |
| [api.md](api.md) | Référence des endpoints HTTP + flux SSE des logs |
| [options.md](options.md) | Page Options : toutes les options, par catégorie (apparence, installation, lancement, logs, système, avancé) |
| [security.md](security.md) | Modèle de sécurité : boucle locale uniquement, données, sources des téléchargements |
| [development.md](development.md) | Lancer les tests, conventions de code, contribuer (nouveau projet, nouvelle règle) |
| [CHANGELOG.md](CHANGELOG.md) | Historique des versions |

## En deux mots

```bash
pip install -r requirements.txt
python run.py        # ouvrir http://127.0.0.1:8787
```

LocalSpaces détecte votre machine, installe et lance des projets ML/AI open source en local,
avec un terminal de logs en direct. Voir [installation.md](installation.md).
