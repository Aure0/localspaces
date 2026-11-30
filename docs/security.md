# Sécurité

## Écoute locale uniquement

- Par défaut, `run.py` lance le serveur sur **`127.0.0.1:8787` uniquement**.
- Toute tentative d'écoute sur une adresse non locale est **refusée** (code 2) :
  `Refus: LocalSpaces n'écoute que sur une adresse locale (127.0.0.1 / localhost).`
- Seul un contournement explicite `LOCALSPACES_ALLOW_REMOTE=1` permet `--host 0.0.0.0`
  (**déconseillé** : l'API permet de lancer des processus et de lire les logs — n'exposez jamais cela).

## Données

- Tout est stocké localement dans `~/.localspaces` (`LOCALSPACES_HOME`) :
  `state.json`, `logs/app.log`, `projects/<id>/{src,venv,models}`.
- Aucun compte, aucune télémétrie, aucun appel sortant effectué par LocalSpaces lui-même.

## Téléchargements

- Les projets et modèles proviennent exclusivement de leurs **sources officielles publiques**
  (dépôts GitHub upstream, releases, Hugging Face) déclarées dans les fiches du catalogue.
- Les étapes `download` peuvent vérifier une empreinte `sha256`.
- pip utilise PyPI (ou l'index déclaré dans la fiche) ; les proxys sont transmis via
  `HTTP_PROXY`/`HTTPS_PROXY`.

## API locale

- L'API (install/start/stop/logs) n'a **aucune authentification** : elle n'est sûre que parce
  que le serveur n'est joignable qu'en local. Ne la rendez pas joignable depuis le réseau.
- Les endpoints de lancement exécutent des commandes déclarées dans le catalogue : traitez
  `catalog/projects/*.json` comme du code (ne chargez que des fiches de confiance).
