# Architecture V0.5

## Services

```mermaid
flowchart TD
    Swagger["Swagger / client HTTP"] --> API["FastAPI"]
    API --> DB[("PostgreSQL 16")]
    API --> Mail["Mailpit / SMTP"]
    Godot["Futur serveur Godot"] -.-> API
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

## Frontière avec le jeu (V0.6)

Le catalogue est la liste des IDs de ressources lue dans le tag v0.4 de Rang Arena
(commit 4da0435). Les modèles et animations ne sont pas concernés.

- Utiliser account UUID et character UUID en complément des identifiants locaux ENet.
- Utiliser un UUID durable et stable pour chaque instance de combat, même après redémarrage.
- Lier l'authentification du serveur Godot à FastAPI. Prévoir un ticket de connexion court
  et à usage unique pour ENet, transport sécurisé et invalidation des anciennes connexions.
- Les clients ne doivent jamais posséder la clé serveur d'enregistrement des matchs.
- Le serveur Godot transmet le résultat officiel au backend une fois le combat terminé.
- Il conserve le même payload et UUID pour les nouvelles tentatives après un échec.
- Gérer un tampon durable de résultats en cas d'indisponibilité API, puis réessayer.
- Verrouiller les modifications de configuration et suppressions de personnages pendant leur
  participation active. Le backend autonome ne connaît pas les parties actives de la V0.4.
- Conserver les règles de la V0.4 : pas d'abandon volontaire, place réservée pendant toute
  la partie, reprise du contrôle et résultats consultables indépendamment.
- Établir le format d'authentification du launcher (V0.7), avec stockage sécurisé du refresh
  token dans le coffre de l'OS. Aucun mot de passe dans la ligne de commande ou les logs.

Ces tâches sont des contrats d'intégration futurs. La V0.5 ne modifie aucun fichier Godot.

## Décisions supplémentaires

Pour le MVP, le backend traite une partie privée terminée sans gagnant comme un match nul,
conservé dans l'historique et compté dans les parties jouées, pas dans les victoires/défaites.
Le win rate est wins / parties PvP terminées, y compris les nuls. Une annulation et un
entraînement sont conservés dans l'historique, exclus de toutes les statistiques PvP.
Les noms actifs sont sensibles à l'unicité après normalisation Unicode NFC + casefold.
Les cinq couleurs sont des teintes neutres blanches par défaut.
