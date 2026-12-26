# Rang Arena Backend — V0.6.6

API REST indépendante du jeu Godot. Comptes vérifiés par email, sessions, personnages,
configuration des sorts, historique et statistiques PvP dans PostgreSQL.

Depuis la V0.6, le jeu `sousou15/rang-arena` 0.6 se connecte à cette API : connexion, personnages,
tickets de jeu, résultats officiels et historique. Le launcher, le site public et l'hébergement
seront développés séparément.
La V0.6.3 ajoute les amis (`Nom#0042`), lus par le jeu 0.6.3 pour la présence et les invitations
privées (migration `0003`, appliquée par `alembic upgrade head` au démarrage comme les autres).
La V0.6.6 ajoute `GET /statistics/me/classes` (statistiques par classe), lu par l’historique du
jeu 0.6.6 ; aucune migration. Tout le contenu du jeu est gratuit
pour cette première version. Ce projet est destiné aux essais locaux.

## 1. Prérequis

- Windows : Docker Desktop (conteneurs Linux, WSL 2) démarré, Git.
- Ubuntu : Docker Engine, plugin Docker Compose v2 et Git.

Tu n'as pas à installer Python ni PostgreSQL sur l'hôte. DBeaver est facultatif.
Vérifie dans un terminal :

```text
docker --version
docker compose version
docker info
git --version
```

Si `docker info` ne fonctionne pas, démarre Docker Desktop ou le service Docker.

## 2. Démarrage

Décompresse le ZIP dans un dossier `rang-arena-backend`. Ouvre le terminal dans
le dossier qui contient **compose.yaml**, pas dans le dépôt Godot.

### Windows (PowerShell)

```powershell
Copy-Item .env.example .env
docker compose up -d --build --wait
docker compose ps
```

Ou utilise `./start.ps1`. Le script crée .env seulement s'il n'existe pas.

### Ubuntu

```bash
cp .env.example .env
docker compose up -d --build --wait
docker compose ps
```

Ou `bash ./start.sh`. Le premier build peut durer plusieurs minutes.
Le service API lance `alembic upgrade head` puis démarre Uvicorn.

| Service | Adresse |
|---|---|
| Swagger | http://localhost:8000/docs |
| État de l'API | http://localhost:8000/health |
| Mailpit | http://localhost:8025 |
| OpenAPI JSON | http://localhost:8000/openapi.json |

Les API et Mailpit sont exposés uniquement sur 127.0.0.1. PostgreSQL est accessible
par le réseau privé Docker. Les variables de .env sont des valeurs de développement
publiques, à remplacer avant tout hébergement. Ne publie pas .env sur GitHub.

## 3. Créer un vrai compte sans site web

Ouvre http://localhost:8000/docs. Déplie **Authentication**, puis
`POST /api/v1/auth/register`. Clique sur Try it out, colle et exécute :

```json
{
  "email": "youssef@rang.test",
  "username": "Youssef",
  "password": "RangTest123!"
}
```

Une réponse 202 est normale. Elle ne confirme pas si l'adresse était déjà utilisée.
Ouvre http://localhost:8025, clique sur le dernier email de Rang Arena, puis **Confirmer mon
adresse** et le bouton de confirmation. Le compte sera activé.

Tu peux aussi copier le jeton présent dans l'URL du mail, puis appeler
`POST /api/v1/auth/verify-email` avec :

```json
{"token": "JETON_DU_MAIL"}
```

Le GET du lien ne consomme pas le jeton. L'action de confirmation le fait une seule fois.
Les adresses en .test sont autorisées en développement.

### Connexion dans Swagger

Appelle `POST /api/v1/auth/login` :

```json
{
  "email": "youssef@rang.test",
  "password": "RangTest123!",
  "remember_me": true
}
```

Copie **access_token** retourné. Clique sur **Authorize** en haut de Swagger, colle le jeton
(seul, sans le préfixe Bearer, l'interface l'ajoute), puis ferme la boîte de dialogue.
Teste `GET /api/v1/accounts/me`.

La dernière connexion révoque immédiatement la session précédente du même compte.
Pour jouer avec plusieurs clients plus tard, crée autant de comptes distincts que nécessaire.

### Création d'un personnage

Toujours dans Swagger, exécute `POST /api/v1/characters` avec :

```json
{
  "name": "Ezzy",
  "class_id": "flambeur",
  "colors": {"color_1": "#A72F48"}
}
```

Les autres couleurs et les dix sorts disposent de valeurs initiales. Les sorts suivent l'ordre fixe
du jeu : les six sorts de la classe dans l'ordre du catalogue, puis quatre sorts communs. Liste avec
`GET /api/v1/characters`. Le catalogue de la V0.4 est consultable dans
`GET /api/v1/characters/catalogue`.

### Comptes et matchs de démonstration

```text
docker compose exec api python -m scripts.seed
```

Cette commande crée 10 comptes vérifiés `joueur1@rang.test` à `joueur10@rang.test`,
avec le mot de passe de démonstration **RangTest123!**, un personnage par compte et
trois résultats de 5v5 fictifs. Elle ne réinitialise pas les mots de passe existants.
Relance-la sans dupliquer les matchs. Le script est interdit hors environnement development.

Connecte-toi au premier compte puis effectue `GET /api/v1/statistics/me` et
`GET /api/v1/matches`. Tu devrais voir 3 parties et 2 victoires pour ce compte
(sur une base fraîche). Les résultats de démonstration ne sont pas de vraies parties.

## 4. Jouer avec Godot (V0.6)

Le serveur de jeu doit connaître l'API et la clé serveur (`SERVER_API_KEY` du .env) :

```text
# Natif (dépôt rang-arena) : RANG_SERVER_KEY = SERVER_API_KEY
.\lancer_serveur.ps1 -Godot "C:\chemin\Godot_v4.7.2-stable_win64.exe"
# Ou dans Docker, avec le dépôt rang-arena à côté de celui-ci :
docker compose --profile jeu up -d --build --wait
```

Le service `jeu` télécharge Godot 4.7.2 pendant le build, publie UDP 7777 sur 127.0.0.1
(`GAME_BIND`, `GAME_SERVER_PORT`) et garde ses résultats en attente dans le volume `jeu_data`.
`GAME_SERVER_HOST`/`GAME_SERVER_PORT` sont aussi renvoyés avec chaque ticket (pour le futur launcher).
Chaque client se connecte avec un compte différent. Voir le README du jeu.

## 5. Examiner PostgreSQL

### Terminal

```text
docker compose exec db psql -U rang -d rang_arena
```

Dans psql : `\dt`, `SELECT name, class_id FROM characters;` et `\q`.

### DBeaver (facultatif)

Lance Compose avec le fichier complémentaire :

```text
docker compose -f compose.yaml -f compose.db-access.yaml up -d
```

Connexion PostgreSQL :

| Paramètre | Valeur par défaut |
|---|---|
| Host | localhost |
| Port | 5432 |
| Database | rang_arena |
| User | rang |
| Password | rang_local_password |

Utilise le mot de passe défini dans .env si tu l'as changé. Le port reste lié à 127.0.0.1.
Pour supprimer cette exposition, exécute ensuite `docker compose up -d` sans l'override.

## 6. Arrêt, redémarrage, tests

```text
docker compose down
docker compose up -d --wait
docker compose logs -f api
docker compose exec api python -m pytest -v
docker compose exec api python -m ruff check app scripts tests
```

`down` conserve le volume PostgreSQL. **Ne lance pas `docker compose down -v`** si tu veux
conserver tes données. Cette commande supprime les volumes du projet.

Les tests utilisent une base dédiée se terminant par `_test`, un schéma temporaire
et un SMTP de test. Ils n'envoient rien à Mailpit et ne modifient pas tes comptes.

## 7. GitHub

Si ton dépôt privé `rang-arena-backend` existe, clone-le près de `rang_arena`, copie
le contenu du ZIP à sa racine en conservant .git. Puis :

```text
git status
git add -A
git commit -m "v0.5 - Accounts, characters and persistence API"
git push origin main
```

Après tes tests locaux, crée le tag si tu le souhaites :

```text
git tag -a v0.5 -m "Rang Arena backend v0.5"
git push origin v0.5
```

## 8. Suite et documents

- [ARCHITECTURE.md](docs/ARCHITECTURE.md) — Services, contrats et décisions.
- [DATABASE.md](docs/DATABASE.md) — Tables et schéma.
- [API.md](docs/API.md) — Routes et payload de combat.
- [DEVELOPMENT.md](docs/DEVELOPMENT.md) — Migrations, sauvegardes, sécurité et tests.
- [TEST_RESULTS.md](docs/TEST_RESULTS.md) — Vérifications effectivement réalisées.
- [AGENTS.md](AGENTS.md) — Conventions pour les futurs développeurs.
- [CHANGELOG.md](CHANGELOG.md) — Historique des versions.

Le launcher, le site web public, une table de présence pour plusieurs serveurs de jeu, HTTPS/DTLS
et la vraie personnalisation des matériaux 3D seront traités ultérieurement.
