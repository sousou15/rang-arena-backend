# API REST /api/v1

Swagger UI est la documentation exécutable. Les routes et IDs ci-dessous sont stables
pour l'intégration V0.6. Réponses JSON en UTF-8. Dates ISO 8601 avec fuseau.
Les messages techniques de l'API sont en anglais ; l'UI Godot les traduira.

## Codes HTTP

| Code | Sens |
|---|---|
| 200 | Succès |
| 201 | Création |
| 202 | Demande email acceptée (réponse générique pour register/resend/forgot) |
| 204 | Déconnexion ou suppression terminée |
| 400 | Jeton email invalide/expiré, suppression non confirmée |
| 401 | Credentials ou session invalides |
| 403 | Email non vérifié, mot de passe de changement incorrect, clé serveur invalide |
| 404 | Objet absent ou non possédé |
| 409 | Nom déjà utilisé, limite personnages, payload résultat contradictoire |
| 422 | Validation Pydantic ou métier |
| 429 | Limite de tentatives, Retry-After |
| 503 | Base de données indisponible |

Header client : `Authorization: Bearer <access_token>`. Les tokens sont opaques.
Le client les traite comme des valeurs sans structure. Ne pas les logguer.

## Auth et compte

| Méthode | Route | Auth | JSON |
|---|---|---|---|
| POST | /auth/register | Non | email, username, password |
| POST | /auth/resend-verification | Non | email |
| POST | /auth/verify-email | Non | token |
| POST | /auth/login | Non | email, password, remember_me (facultatif) |
| POST | /auth/refresh | Non | refresh_token |
| POST | /auth/logout | Bearer | — |
| POST | /auth/forgot-password | Non | email |
| POST | /auth/reset-password | Non | token, new_password |
| POST | /auth/confirm-email-change | Non | token |
| GET | /accounts/me | Bearer | — |
| POST | /accounts/me/password | Bearer | current_password, new_password |
| POST | /accounts/me/email | Bearer | current_password, new_email |

Mot de passe : 12 à 128 caractères en création. Pseudo : 3 à 20, commence par une
lettre, lettres/chiffres et tiret/underscore. Pas de rôle ni d'admin.
Après login ou refresh, réponse :

```json
{
  "access_token": "TOKEN_ALÉATOIRE",
  "refresh_token": "AUTRE_TOKEN_ALÉATOIRE",
  "token_type": "bearer",
  "expires_in": 1799,
  "refresh_expires_in": 2591999
}
```

Les durées sont des exemples en secondes. Le renouvellement remplace les deux jetons.
Ne pas effectuer deux refresh simultanés. Si le login du même compte est utilisé sur un
autre appareil, l'ancien appareil reçoit une 401 et revient à la connexion.

## Personnages

| Méthode | Route | Auth |
|---|---|---|
| GET | /characters/catalogue | Non |
| GET | /characters/name-available?name=Ezzy | Bearer |
| GET | /characters | Bearer |
| POST | /characters | Bearer |
| GET | /characters/{id} | Bearer |
| PATCH | /characters/{id} | Bearer |
| POST | /characters/{id}/select | Bearer |
| DELETE | /characters/{id}?confirm=true | Bearer |

POST :

```json
{"name":"Ezzy","class_id":"flambeur","colors":{"color_1":"#9A3344"}}
```

PATCH (modification partielle de couleurs, remplacement de la liste de sorts entière si fournie) :

```json
{
  "colors":{"color_2":"#FFC17A"},
  "spells":["flambade","sang_brulant","aura_sang","ruee","rage","fournaise","rondache","pas","tir","vigilance"]
}
```

Le champ last_used_at se met à jour via select. La liste inclut last_character_id et limit.
Aucun champ account_id, name ou class_id n'est modifiable par PATCH.

## Historique et statistiques

| Méthode | Route | Auth |
|---|---|---|
| GET | /matches?offset=0&limit=20 | Bearer |
| GET | /matches?character_id=UUID&mode=private | Bearer |
| GET | /matches/{id} | Bearer |
| GET | /statistics/me | Bearer |
| GET | /statistics/characters/{id} | Bearer |

Limit 1..100, offset >=0, mode facultatif private/training. Seuls les matchs auxquels
le compte a participé sont consultables. Même les personnages supprimés conservent
leurs statistiques. Les participants ne divulguent pas d'email, de mot de passe ni de token.

## Dépôt d'un résultat (serveur uniquement)

`POST /api/v1/internal/matches`

Header **X-Server-Key** égal à SERVER_API_KEY. Aucun token joueur ne peut remplacer cette
clé. En environnement local, Swagger peut afficher ce champ pour les tests. Ne distribue
jamais la clé serveur avec le client ni le launcher.

Exemple à deux personnages (remplace les UUID par ceux retournés par l'API) :

```json
{
  "id":"48cbe6ce-3b08-4dcf-90f4-4c706bc01bd4",
  "mode":"private",
  "status":"completed",
  "map_id":"grand_theatre",
  "started_at":"2026-01-01T10:00:00Z",
  "ended_at":"2026-01-01T10:12:00Z",
  "turns":12,
  "winner_team":0,
  "participants":[
    {
      "character_id":"702a66d1-1dc4-450c-bb93-ed4a944392f9",
      "team":0,
      "damage_dealt":9550,
      "damage_taken":4200,
      "healing_done":350,
      "shields_given":220
    },
    {
      "character_id":"313a730d-9971-4357-9af7-10a45dc9797a",
      "team":1,
      "damage_dealt":4200,
      "damage_taken":9550,
      "healing_done":0,
      "shields_given":0
    }
  ]
}
```

Réponse initiale : 201, `{"id":"...","created":true}`.
Retry du même UUID avec le même payload (même ordre des participants) : 200,
`{"id":"...","created":false}`. Payload différent pour un UUID existant : 409.

Pour un entraînement, mode training, un humain et un participant bot sous la forme
`{"bot_class":"farba","team":1,"damage_dealt":300}`. Pour une annulation,
status cancelled, winner_team null. Un match nul terminé utilise completed + null.
Les équipes sont équilibrées (1 à 5), identifiants uniques de comptes et de personnages.
Un personnage supprimé peut encore être référencé pour préserver un résultat tardif.
Le gagnant est déclaré par le serveur autorisé. L'API ne recalcule pas les règles de combat.

## Pour V0.6

Le serveur Godot devra faire valider l'identité du compte avant de joindre ENet, récupérer
les personnages et garantir qu'une seule partie est active par compte. L'API V0.5 ne reçoit
pas les événements de partie en cours. Les tickets de jeu et la protection des mutations
hors combat feront partie de l'intégration, au même titre que les retries de résultats.
