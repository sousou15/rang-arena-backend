# Rang Arena Backend

Ce dépôt est le backend de persistance de Rang Arena. Langue des noms de code Python : anglais.
Documents et messages destinés au joueur : français quand cela s'applique.

## Règles de travail

- Python 3.12, FastAPI, SQLAlchemy synchrone 2, PostgreSQL, Alembic, Pydantic.
- Utiliser Ruff, PEP 8, annotations de types, modules cohérents.
- Modifier toute évolution de schéma via une migration Alembic relue.
- Ne pas utiliser create_all() comme mécanisme de migration en production.
- Les identités sont des UUID indépendants de la session/connexion ENet.
- Les tokens sont opaques, hachés au repos et révocables.
- Ne jamais afficher de mots de passe, tokens, clés serveur ou secrets dans les logs.
- Pas de données ou de clés de production dans Git.
- Une seule session par compte. Des comptes distincts peuvent venir du même PC/IP.
- Pas de rôles, administrateurs, bannissement, boutique, monnaie, matchmaking ou progression.
- Maximum 10 personnages configurables, même classe possible, suppression logique.
- Noms actifs uniques indépendamment de la casse. Ne pas renommer ni changer la classe.
- Six sorts de classe + quatre communs. Ordre conservé.
- Seul un serveur autorisé écrit les résultats. Un résultat est atomique et idempotent.
- Les stats ignorent entraînements et annulations et conservent les personnages supprimés.
- Les tests ne doivent jamais effacer les données du développeur. Base dédiée _test.
- Actualiser docs/API.md et docs/DATABASE.md si les contrats changent.

## Périmètres

V0.5 = backend autonome. Le dépôt Godot v0.4 est `sousou15/rang-arena`.
V0.6 = intégrer API et Godot, serveur Docker, tickets ENet, verrouillage des parties actives.
V0.7 = launcher, design Rang Arena (mauve/cuivre/doré), projet indépendant.

Lancer : docker compose up -d --build --wait
Tester : docker compose exec api python -m pytest -v
