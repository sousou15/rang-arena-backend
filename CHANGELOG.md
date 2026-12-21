# Changelog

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
