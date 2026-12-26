# Vérifications V0.6.6

Environnement : Linux, Python 3.12, PostgreSQL 16 (serveur local), Godot 4.7.2 stable officiel.

| Vérification | Résultat |
|---|---|
| pytest (32 tests précédents + `test_class_statistics` : liste vide, deux classes avec victoires/défaites, annulé et entraînement ignorés, isolation entre comptes, 401 sans token, personnage supprimé conservé, somme égale à `/statistics/me`) | 33/33 OK |
| ruff check, ruff format --check | OK |
| `tests/e2e_comptes.sh` du jeu 0.6.6 contre cette API (uvicorn), dont l’historique de joueur8 avec les statistiques par classe | 18/18 OK |
| `GET /statistics/me/classes` lu par le jeu (compte joueur1, 15 parties) : une ligne Flambeur, 93 % de victoires | OK |

À effectuer chez toi : build Docker Desktop.

# Vérifications V0.6.3

Environnement : Linux, Python 3.12, PostgreSQL 16 (serveur local), Godot 4.7.2 stable officiel.
Images Docker non construites (Docker Hub inaccessible depuis cet environnement).

| Vérification | Résultat |
|---|---|
| pytest (25 tests précédents + 7 tests amis : demande/acceptation/liste avec classe, introuvable/soi-même/casse, refus puis nouvelle demande immédiate, demandes croisées, demandes simultanées en parallèle, retrait/annulation/route interne, limite 30 par heure) | 32/32 OK |
| Demandes simultanées A→B et B→A (threads) : une seule amitié, aucun interblocage, 3 exécutions | OK |
| alembic upgrade 0002 → 0003 sur la base de développement, `alembic check` | OK |
| ruff check, ruff format --check | OK |
| `tests/e2e_comptes.sh` du jeu 0.6.3 contre cette API (uvicorn) : connexion permanente, demande d'ami acceptée, présence, invitation et salon rejoint, serveur de jeu relancé pendant le menu | OK |

À effectuer chez toi : build Docker Desktop, parcours Windows complet.

# Vérifications V0.6.0

Environnement : Linux, Python 3.12, PostgreSQL 16 (serveur local), Godot 4.7.2 stable officiel.
Docker est présent mais le registre Docker Hub est inaccessible depuis cet environnement :
les images n'ont pas pu être construites (`docker compose config` validé, profil `jeu` compris).

| Vérification | Résultat |
|---|---|
| pytest (18 tests V0.5 + 7 tests V0.6 : tickets, usage unique concurrent, expiration, remplacement, fiche interne et propriété, ordre des sorts, migration 0002 avec données V0.5) | 25/25 OK |
| `own_character_id` dans l'historique (test_matches) | OK |
| alembic upgrade 0001 → 0002 sur la base de développement, `alembic check` | OK |
| ruff check, ruff format --check | OK |
| API servie par uvicorn + seed, puis tests de bout en bout du dépôt rang-arena (`tests/e2e_comptes.sh`) : connexion, tickets, fiches lues par le serveur, deux combats privés et un entraînement enregistrés, historique et statistiques | OK |
| Contrôle SQL après E2E : vainqueur, tours, durée, dégâts par personnage, 6 tickets consommés une fois | OK |

À effectuer chez toi : build Docker Desktop (API et profil `jeu`), parcours Windows complet.

# Vérifications V0.5.0

Environnement de développement disponible : Linux, Python 3.12.16,
PostgreSQL 16.2 (serveur réel, TCP local), bibliothèques du projet installées.
Aucun moteur Docker ni PowerShell disponible dans cet environnement.

## Exécuté

| Vérification | Résultat |
|---|---|
| Installation des dépendances dans un venv neuf et pip check | OK |
| Construction de la wheel et présence des deux templates HTML | OK |
| Migration Alembic initiale, upgrade / downgrade / upgrade dans un schéma de test | OK |
| alembic check (modèles conformes aux migrations) | OK |
| Suite pytest avec PostgreSQL et SMTP local aiosmtpd | 18 tests réussis |
| Relance des tests après extraction du ZIP dans un dossier vide avec venv neuf | 18/18 OK |
| API HTTP Uvicorn, Swagger, health, login avec un compte seed | OK |
| Seed exécuté deux fois : 10 comptes, 10 personnages, 3 matchs, 30 participants | OK |
| Redémarrage de PostgreSQL, lecture du compte et des 3 résultats | OK |
| pg_dump custom et pg_restore dans une base séparée | OK (10/10/3/30) |
| Ruff check et format --check | OK |
| Lecture YAML des fichiers Compose et syntaxe sh des scripts Linux | OK |
| Script init-db.sh avec PostgreSQL local (base de test existante) | OK |

Les tests couvrent SMTP réel et activation via le lien, expiry et usage unique des jetons,
mot de passe oublié / changé, changement d'email, login concurrent / refresh concurrent,
révocation, limite de tentatives, confidentialité des réponses, accès par propriétaire,
unicité des noms, limite de personnages y compris concurrence, couleurs et sorts,
suppression logique, stats de compte et de personnage, résultat 5v5, nul, annulation,
entraînement, idempotence parallèle, refus de faux résultat, rollback des résultats invalides,
nettoyage et refus de seed hors développement.

Commandes de référence dans le projet :

```text
python -m alembic upgrade head
python -m alembic check
python -m pytest -q
python -m ruff check app scripts tests alembic
python -m ruff format --check app scripts tests alembic
```

Avertissement non bloquant : Starlette signale une future dépréciation de httpx dans TestClient.

## À effectuer chez toi lors du premier lancement

- Docker Desktop sous Windows (ou Docker Engine Ubuntu) : build réel des images et
  démarrage de Compose, healthchecks, initialisation du volume et de la BDD de test.
- Mailpit (UI port 8025) : recevoir un email d'inscription avec la configuration Compose.
  Le protocole SMTP et les templates ont déjà été testés hors Docker.
- Tester les wrappers PowerShell et la sauvegarde/restauration dans les conteneurs.
  Les opérations PostgreSQL elles-mêmes ont été testées en dehors de Docker.
- Tests par Docker Compose avec `docker compose exec api python -m pytest -v`.
- Tests Godot, ENet avec comptes réels et déploiement Internet : hors périmètre,
  à faire en V0.6 et ultérieurement.

Cette version est locale. Elle n'a pas fait l'objet d'un audit de sécurité de production.
