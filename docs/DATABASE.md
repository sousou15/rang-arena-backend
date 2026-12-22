# PostgreSQL — Schéma V0.6.3

Révisions Alembic `0001` puis `0002` (V0.6). Huit tables métier/techniques, plus `alembic_version`.
Toutes les dates utilisent TIMESTAMPTZ. UUID pour les entités durables.
Les mots de passe et jetons bruts ne sont jamais stockés.

```mermaid
erDiagram
    ACCOUNTS ||--o| AUTH_SESSIONS : "session active"
    ACCOUNTS ||--o{ EMAIL_TOKENS : "actions"
    ACCOUNTS ||--o{ CHARACTERS : "possède"
    ACCOUNTS ||--o{ MATCH_PARTICIPANTS : "joue"
    CHARACTERS ||--o{ MATCH_PARTICIPANTS : "participe"
    MATCHES ||--|{ MATCH_PARTICIPANTS : "comprend"
    RATE_LIMITS {
        string key PK
        datetime window_start PK
        int count
    }
```

## accounts

| Champ | Type | Description |
|---|---|---|
| id | UUID PK | Identité permanente |
| email | VARCHAR(254) UNIQUE | Adresse normalisée, privée |
| username | VARCHAR(20) | Identité publique |
| username_key | VARCHAR(80) | Casefold Unicode |
| discriminator | INTEGER | 0000..9999 |
| password_hash | VARCHAR(512) | Argon2id |
| created_at | TIMESTAMPTZ | Création |
| verified_at | TIMESTAMPTZ nullable | Activation email |
| last_login_at | TIMESTAMPTZ nullable | Dernière connexion |

UNIQUE(username_key, discriminator) garantit les pseudos publics.

## auth_sessions

| Champ | Type |
|---|---|
| id | UUID PK |
| account_id | UUID FK, UNIQUE |
| access_digest | VARCHAR(64) UNIQUE |
| refresh_digest | VARCHAR(64) UNIQUE |
| created_at | TIMESTAMPTZ |
| access_expires_at | TIMESTAMPTZ |
| expires_at | TIMESTAMPTZ, index |

Une seule ligne par compte, renouvelée ou supprimée à chaque nouvelle connexion.
Supprimée lors du logout ou du changement de credentials.

## email_tokens

| Champ | Type |
|---|---|
| digest | VARCHAR(64) PK |
| account_id | UUID FK |
| purpose | VARCHAR(20), verify/reset/change_email |
| target_email | VARCHAR(254) nullable |
| expires_at | TIMESTAMPTZ |
| used_at | TIMESTAMPTZ nullable |

Le token brut est transmis uniquement dans le courriel. Une demande de même type invalide
la précédente. Les tokens expirés sont purgés avec scripts.cleanup.

## game_tickets (V0.6, révision 0002)

| Champ | Type |
|---|---|
| digest | VARCHAR(64) PK, SHA-256 du ticket |
| account_id | UUID FK accounts, CASCADE, index |
| created_at | TIMESTAMPTZ |
| expires_at | TIMESTAMPTZ, index |
| used_at | TIMESTAMPTZ nullable |

Ticket de connexion au serveur de jeu, à usage unique. Le ticket brut n'est jamais stocké.
Une nouvelle demande marque les anciens tickets non utilisés comme utilisés.
`scripts.cleanup` supprime les tickets expirés.

## friendships (V0.6.3, révision 0003)

| Champ | Type |
|---|---|
| id | UUID PK |
| account_low | UUID FK accounts, CASCADE, index |
| account_high | UUID FK accounts, CASCADE, index |
| requester_id | UUID (l'un des deux comptes) |
| status | VARCHAR : `pending` ou `accepted` |
| created_at | TIMESTAMPTZ |
| responded_at | TIMESTAMPTZ nullable |

Contraintes : `uq_friendships_account_low_account_high`, `ck_friendships_ordered_pair`
(`account_low < account_high`), `ck_friendships_status_valid`, `ck_friendships_requester_in_pair`.
Une seule ligne par paire, quel que soit le sens : la demande est insérée avec
`ON CONFLICT DO NOTHING`, puis la ligne existante est relue `FOR UPDATE`. Un refus supprime la
ligne. Supprimer un compte supprime ses amitiés.

## characters

| Champ | Type |
|---|---|
| id | UUID PK |
| account_id | UUID FK, index |
| name | VARCHAR(20) |
| name_key | VARCHAR(80) |
| class_id | VARCHAR(40) |
| colors | JSONB (objet) |
| spells | JSONB (liste ordonnée) |
| created_at | TIMESTAMPTZ |
| last_used_at | TIMESTAMPTZ nullable |
| deleted_at | TIMESTAMPTZ nullable |

Index unique partiel `uq_characters_active_name` sur name_key WHERE deleted_at IS NULL.
Un personnage supprimé conserve son UUID et ses relations. Son nom est libéré pour
un nouveau personnage. Un verrou sur le compte protège le plafond de personnages
actifs lors de créations concurrentes. Le nom et la classe ne sont pas modifiables.
Le dernier personnage utilisé est le personnage actif au last_used_at le plus récent.

JSONB couleurs :

```json
{"color_1":"#FFFFFF","color_2":"#FFFFFF","color_3":"#FFFFFF","color_4":"#FFFFFF","color_5":"#FFFFFF"}
```

JSONB sorts (exemple Flambeur) :

```json
["flambade","sang_brulant","aura_sang","ruee","rage","fournaise","rondache","pas","souffle","bandage"]
```

Ordre fixe (V0.6) : les six sorts de classe dans l'ordre du catalogue, puis quatre communs
distincts parmi six, dans l'ordre choisi. La migration `0002` a réordonné les personnages créés
en V0.5 (sorts de classe remis dans l'ordre du catalogue, communs dans leur ordre d'origine). Le catalogue est versionné dans le code backend.

## matches

| Champ | Type |
|---|---|
| id | UUID PK fourni par le serveur |
| mode | VARCHAR(20), private/training |
| status | VARCHAR(20), completed/cancelled |
| map_id | VARCHAR(80) |
| team_size | INTEGER 1..5 |
| winner_team | INTEGER nullable, 0/1 |
| started_at | TIMESTAMPTZ |
| ended_at | TIMESTAMPTZ, index |
| turns | INTEGER |
| payload_digest | VARCHAR(64) |

Durée calculée à partir des dates. Le hash de payload permet de détecter un retry
identique ou une tentative de modifier un résultat déjà déposé. Les résultats
sont immuables par l'API publique. `winner_team=NULL` représente un nul ou une annulation
selon status.

## match_participants

| Champ | Type |
|---|---|
| id | UUID PK |
| match_id | UUID FK, index |
| character_id | UUID FK nullable, index |
| account_id | UUID FK nullable, index |
| seat | INTEGER |
| name | VARCHAR(24), snapshot |
| class_id | VARCHAR(40), snapshot |
| team | INTEGER 0/1 |
| damage_dealt | INTEGER >=0 |
| damage_taken | INTEGER >=0 |
| healing_done | INTEGER >=0 |
| shields_given | INTEGER >=0 |

Uniqueness: (match_id, seat), (match_id, character_id), (match_id, account_id).
Pour un bot les deux FK d'identité sont NULL. Une partie privée comporte 2 à 10
personnages de comptes distincts. L'entraînement est un duel humain/bot.
Stocks d'historique et de statistiques utilisent les snapshots. L'API résout le nom,
la classe et le compte humain depuis le personnage en BDD et non depuis un payload client.

## rate_limits

PK composite (key, window_start), count INTEGER. La clé est un digest de l'action et
de l'identité (IP ou adresse/UUID selon l'opération). Compteurs atomiques PostgreSQL.
Le script de nettoyage supprime les fenêtres de plus de deux jours.

## Calcul des statistiques

Agrégations SQL de matchs private + completed. Aucun compteur de victoire modifiable
par le joueur. Pas de duplication de statistiques à maintenir dans accounts/characters.
Les matchs annulés et les entraînements restent visibles dans l'historique mais exclus
des statistiques. Les personnages supprimés continuent de contribuer aux totaux du compte.
