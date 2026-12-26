# Changelog

## 0.6.6

- `GET /statistics/me/classes` (jeu `rang-arena` 0.6.6, page Historique) : une ligne par classe
  jouée, mêmes champs que `/statistics/me` plus `class_id`, calculée en une requête PostgreSQL
  (`GROUP BY class_id`). Même périmètre que les autres statistiques : combats privés terminés
  uniquement, personnages supprimés compris. Tri : la plus jouée d’abord, puis par `class_id`.
- Aucune migration, aucun changement des routes existantes.

## 0.6.3

- Amis (jeu `rang-arena` 0.6.3) : table `friendships` (migration `0003`), une ligne par paire
  ordonnée de comptes, statut `pending` ou `accepted`.
- `GET /friends`, `POST /friends/requests` (`Nom#0042`), `POST /friends/{id}/accept`,
  `POST /friends/{id}/decline`, `DELETE /friends/{id}`.
- Règles : une seule demande en attente par paire ; deux demandes croisées deviennent une amitié ;
  un refus supprime la demande et autorise une nouvelle demande immédiatement ; 30 demandes par
  heure et par compte. Pas de blocage pour l’instant.
- `GET /internal/accounts/{id}/friends` (clé serveur) : liste lue par le serveur de jeu pour la
  présence et les invitations.
- Verrou du compte courant : `SELECT … FOR NO KEY UPDATE` au lieu de `FOR UPDATE`
  (`locked_account`, `by_email(lock=True)`). Une insertion avec clé étrangère vers `accounts`
  prend un verrou KEY SHARE, incompatible avec FOR UPDATE : deux comptes qui s’ajoutaient au même
  instant se bloquaient mutuellement (interblocage). La sérialisation des requêtes d’un même
  compte est inchangée.

## 0.6.0

- Intégration avec le jeu Godot `rang-arena` 0.6.
- Tickets de jeu : `POST /game/tickets` (usage unique, 60 s, ancien ticket annulé) et
  `POST /internal/game/tickets/redeem` (clé serveur). Migration `0002` (table `game_tickets`).
- `GET /internal/characters/{id}?account_id=` : fiche officielle lue par le serveur de jeu.
- Ordre fixe des sorts de Godot (6 de classe dans l’ordre du catalogue, puis 4 communs) ;
  la migration `0002` réordonne les personnages existants.
- `catalogue_version` dans `GET /characters/catalogue` (contrôlé par le serveur de jeu au démarrage).
- `own_character_id` dans l’historique : personnage du compte qui consulte.
- Nettoyage des tickets expirés dans `scripts.cleanup`.
- Service Compose facultatif `jeu` (profil `jeu`) : serveur Godot construit depuis `../rang-arena`.

## 0.5.0

- Première API autonome FastAPI et PostgreSQL.
- Inscription, email de validation, activation, login, refresh, logout, reset et changement email.
- Session unique par compte avec multicompte libre.
- Personnages, cinq zones de couleurs, six sorts de classe et quatre communs ordonnés.
- Soft delete, unicité des noms et quota configurable.
- Résultats privés/training, idempotence UUID, historique paginé, statistiques SQL.
- Docker Compose local, Mailpit, Swagger, migrations, données de démonstration et tests.
- Documentation Windows/Ubuntu, backups et maintenance.
