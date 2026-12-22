# Architecture V0.6.3

## Services

```mermaid
flowchart TD
    Swagger["Swagger / client HTTP"] --> API["FastAPI"]
    API --> DB[("PostgreSQL 16")]
    API --> Mail["Mailpit / SMTP"]
    Client["Client Godot"] --> API
    Godot["Serveur Godot (ENet)"] --> API
    Launcher["Futur launcher"] -.-> API
```

Un monolithe FastAPI modulaire. Un processus API et une BDD suffisent pour le développement.
Il n'y a pas de Redis, de microservice, de rôle admin ni de système de bannissement. La logique
de combat reste du GDScript dans `rang-arena`. Le backend n'exécute pas de combat.

## Organisation du code

| Module | Responsabilité |
|---|---|
| app/core | Configuration, temps UTC, hachage, validation |
| app/database | SQLAlchemy, session par requête |
| app/accounts | Modèle Account et modifications du compte |
| app/auth | Inscription, activation, sessions, rate limits, récupération |
| app/characters | Catalogue V0.4, personnages, couleurs et sorts |
| app/matches | Écriture autorisée des résultats, historique |
| app/statistics | Agrégation SQL des résultats PvP |
| app/mail | Templates HTML, transport SMTP |
| alembic | Évolution explicite du schéma PostgreSQL |
| scripts | Données de test, nettoyage, opérations locales |
| tests | Tests HTTP, SQL et SMTP isolés |

Routes fines → validations Pydantic → services métier → modèles SQLAlchemy 2.
Ce backend utilise des handlers synchrones et des sessions SQLAlchemy synchrones sur psycopg.
Chaque requête a sa propre transaction, avec commit explicite après une mutation et rollback
à la sortie si nécessaire.

## Identité et sessions

Account.id est une identité permanente UUID. Les jetons ne sont pas des identités.
Le pseudo public est username + discriminant numérique à quatre chiffres.

Les tokens sont opaques (32 octets aléatoires encodés URL-safe).
Seul le SHA-256 du token est conservé. Un mot de passe est haché par Argon2id.
Une nouvelle connexion remplace la ligne de session existante. Les vérifications
d'accès et le renouvellement consultent donc l'état serveur à chaque requête.

Le refresh token tourne à chaque renouvellement. Toute utilisation d'un ancien access/refresh
token est refusée après remplacement. Durée absolue de 12 h ou 30 j si remember_me,
access token de 30 min maximum, paramètres configurables.
Les opérations sensibles verrouillent la ligne account dans une transaction PostgreSQL.
Une connexion HTTP déjà en cours peut terminer avant le remplacement de session.

Le limiteur utilise des compteurs horaires PostgreSQL par IP et identité. Cela protège
contre certains abus sans limiter l'utilisation des comptes multiples ni appliquer un
bannissement. C'est une protection simple pour le développement, à compléter avant Internet.

## Flux email

Inscription -> compte non vérifié -> token verify -> email SMTP -> confirmation POST.
GET du lien affiche un formulaire (aucune mutation lors du passage d'un scanner de liens).
Un token est à usage unique, expirant. Le renvoi invalide les anciens liens du même type.
Changement d'email validé sur la nouvelle adresse et soumis à l'ancien mot de passe.
Changements d'identifiants sensibles révoquent toutes les sessions. Le client devra
se reconnecter. Les liens ne sont pas loggés par Uvicorn (access logs désactivés dans Compose).
Mailpit stocke des emails locaux. Le passage à un SMTP réel relève du déploiement.

L'envoi se fait après commit en mode synchrone. Une panne SMTP est loggée sans donnée
personnelle et le joueur pourra demander un nouveau lien. Pas de queue email en V0.5.

## Intégration avec le jeu (V0.6)

```mermaid
sequenceDiagram
    participant C as Client Godot
    participant A as API
    participant S as Serveur Godot
    C->>A: POST /auth/login, GET /characters
    C->>A: POST /game/tickets (Bearer)
    A-->>C: ticket (60 s, usage unique)
    C->>S: ENet bonjour {ticket}
    S->>A: POST /internal/game/tickets/redeem (X-Server-Key)
    A-->>S: account_id, display_name
    S-->>C: bonjour {jeton de reprise}
    C->>S: creer / rejoindre {personnage}
    S->>A: GET /internal/characters/{id}?account_id=
    Note over S: fiche relue au lancement puis figée
    S->>A: POST /internal/matches (file durable, mêmes UUID et contenu)
    C->>A: GET /matches, /statistics
```

- Le serveur Godot reste seul juge du combat. L'API ne connaît ni salons ni combats en cours.
- Les reconnexions ENet utilisent un jeton de reprise émis par le serveur de jeu, sans passer par
  l'API : une indisponibilité de l'API ne coupe pas une partie en cours.
- Une seule session ENet par compte (la plus récente remplace l'ancienne) : un compte ne participe
  qu'à une partie. Avec plusieurs serveurs de jeu, une table de présence côté API sera nécessaire.
- Pas de verrou sur les personnages pendant un combat : le serveur fige une copie au lancement et
  l'API accepte les résultats de personnages supprimés.
- Le serveur de jeu compare le catalogue de l'API au sien au démarrage et refuse de tourner s'ils
  diffèrent (même classes, même sorts, même ordre).
- Les clients ne possèdent jamais la clé serveur ; le serveur la lit dans `RANG_SERVER_KEY`.
- Le futur launcher remplacera l'écran de connexion du jeu : il lui suffira de fournir la session
  (stockée dans le coffre du système) ; tickets et serveur de jeu ne changent pas.
- Avant Internet : HTTPS devant l'API, DTLS pour ENet (tickets et jetons circulent en clair
  aujourd'hui), revue de sécurité.

## Amis, présence et invitations (V0.6.3)

- L'API stocke les amitiés (demandes, acceptations). Elle ne connaît pas la présence.
- Le client garde une connexion ENet permanente au serveur de jeu dès la connexion au compte.
  À l'accueil, le serveur lit la liste d'amis (`GET /internal/accounts/{id}/friends`) et envoie
  la présence des amis connectés ; il diffuse ensuite les changements (en ligne, en salon,
  en combat, hors ligne).
- Après une action sur les amis dans l'API, le client prévient le serveur de jeu (`amis_maj`),
  qui relit les deux listes.
- Les invitations passent uniquement par le serveur de jeu : entre amis, vers le salon de
  l'invitant, valables 60 s.
- Si le serveur de jeu est arrêté, le menu, les personnages, l'historique et la liste d'amis
  restent disponibles par l'API (statuts affichés comme indisponibles).
- Le verrou du compte courant est `FOR NO KEY UPDATE` : il sérialise les requêtes d'un compte
  sans bloquer les insertions qui référencent ce compte (clés étrangères).
- Avec plusieurs serveurs de jeu, la présence devra être partagée (table de présence ou bus).

## Décisions supplémentaires

Pour le MVP, le backend traite une partie privée terminée sans gagnant comme un match nul,
conservé dans l'historique et compté dans les parties jouées, pas dans les victoires/défaites.
Le win rate est wins / parties PvP terminées, y compris les nuls. Une annulation et un
entraînement sont conservés dans l'historique, exclus de toutes les statistiques PvP.
Les noms actifs sont sensibles à l'unicité après normalisation Unicode NFC + casefold.
Les cinq couleurs sont des teintes neutres blanches par défaut.
