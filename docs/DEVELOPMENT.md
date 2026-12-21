# Développement et exploitation locale

## Commandes quotidiennes

```text
docker compose up -d --build --wait
docker compose ps
docker compose logs --tail=100 api
docker compose exec api python -m pytest -v
docker compose exec api python -m ruff check app scripts tests
docker compose exec api python -m ruff format --check app scripts tests
docker compose down
```

Les sources sont intégrées à l'image pendant le build. Après modification, reconstruis.
Le runtime tourne avec un utilisateur non-root. Ne monte pas de secrets dans le ZIP.
Le profil de développement de Compose n'est pas destiné à Internet.

## Scripts

| Windows | Ubuntu | Rôle |
|---|---|---|
| .\start.ps1 | bash start.sh | Copie .env si absent, build + démarrage |
| .\stop.ps1 | bash stop.sh | Arrêt sans supprimer volumes |
| .\seed.ps1 | bash seed.sh | Comptes et résultats de démonstration |
| .\test.ps1 | bash test.sh | Tests |
| .\backup.ps1 | bash backup.sh | Dump binaire local |
| .\restore.ps1 -Backup backups/fichier.dump | bash restore.sh backups/fichier.dump | Restauration confirmée |

Si PowerShell bloque un script, utiliser directement les commandes Docker du README,
ou autoriser le script uniquement pendant la session locale avec
`Set-ExecutionPolicy -Scope Process Bypass`.

## Migrations Alembic

Ajouter une colonne au modèle SQLAlchemy, générer et relire le script.

Pour éviter de perdre la migration générée dans le conteneur, utilise un bind mount
sur le dossier alembic lors de la génération (depuis la racine du dépôt) :

```text
docker compose run --rm --user root -v "./alembic:/app/alembic" api alembic revision --autogenerate -m "Describe change"
```

Sur Ubuntu, si nécessaire, corrige les droits des nouveaux fichiers du dossier alembic
ou exécute la génération directement avec ton environnement Python local.
Relis les opérations, surtout les suppressions/renommages. Applique :

```text
docker compose up -d --build --wait
docker compose exec api alembic current
docker compose exec api alembic check
docker compose exec api alembic history
```

Le downgrade de la migration initiale supprime les sept tables. Ne le lance pas
sur une base que tu veux conserver. La commande de start ne fait que l'upgrade.

## Tests avec une base isolée

Le script init-db.sh crée `rang_arena_test` pendant l'initialisation du premier volume.
Chaque exécution pytest crée un schéma test_<uuid> et l'efface en fin de parcours.
En cas de terminaison forcée il peut rester un schéma dans la base de test.
La base utilisée doit finir par `_test`; le code refuse un environnement production.
`TEST_DATABASE_URL` permet de viser une autre base de test PostgreSQL.
Si tu as créé le volume avant le script d'initialisation, crée la BDD de test sans
effacer le volume :

```text
docker compose exec db createdb -U rang rang_arena_test
```

Le SMTP des tests fonctionne en mémoire dans le conteneur pytest via aiosmtpd.
Il vérifie le transport, le contenu et l'activation par HTTP. La boîte Mailpit
est réservée aux essais manuels.

## Backup / restore

Les wrappers créent des fichiers PostgreSQL custom (.dump) dans backups/.
L'API peut rester disponible pendant le dump. Le restore s'arrête pour empêcher
les écritures concurrentes, demande explicitement RESTORE puis utilise
pg_restore --clean --if-exists --single-transaction --exit-on-error.
Toujours faire une nouvelle sauvegarde avant de restaurer un ancien état.
Le dump contient les données de compte, hashes et sessions, garde-le privé.
Après restauration d'une version antérieure, prévoir de révoquer les sessions si
elles ne doivent pas redevenir actives.
Les commandes manuelles pour copier un dump sans redirection binaire PowerShell :

```text
docker compose exec -T db pg_dump -U rang -d rang_arena -Fc -f /tmp/rang.dump
docker compose cp db:/tmp/rang.dump ./rang.dump
docker compose exec -T db rm /tmp/rang.dump
```

## Nettoyage des identifiants temporaires

```text
docker compose exec api python -m scripts.cleanup
```

Supprime les sessions et liens email expirés ainsi que les vieux compteurs horaires.
Ne supprime ni joueurs ni historique. À lancer ponctuellement en local et à planifier
en production.

## Configuration avant hébergement (phase ultérieure)

La V0.5 est un backend local. Ne publie ni les ports de PostgreSQL/Mailpit, ni cette
configuration de test vers Internet.

- ENVIRONMENT=production, PUBLIC_BASE_URL en HTTPS, SMTP réel avec TLS,
  domaine mail vérifié et nouvelle clé serveur aléatoire.
- Remplacer toutes les valeurs .env d'exemple par des secrets uniques.
- Utiliser une base dédiée et un utilisateur PostgreSQL à privilèges limités.
  Séparer le rôle de migrations du rôle de l'application si nécessaire.
- Construire le target Docker runtime. Appliquer Alembic comme étape de déploiement avant la
  mise en service. Supprimer le bind de scripts/init-db.sh en production.
- Désactiver Swagger si souhaité. Configurer un proxy HTTPS, la gestion correcte des IP de
  confiance, la taille maximale des requêtes, les limites d'abus et les journaux sans secrets.
- Prévoir backups hors VPS, alertes et nettoyage périodique.
- Sécuriser le transport ENet et l'échange de tickets de jeu en V0.6.
- Faire une revue de sécurité avant ouverture publique. L'envoi SMTP synchrone peut
  créer des différences de temps de réponse selon l'existence du compte. Prévoir une
  queue email et uniformiser les réponses avant l'ouverture d'une inscription publique.

Documentation de référence :
- FastAPI https://fastapi.tiangolo.com/
- Alembic https://alembic.sqlalchemy.org/
- OWASP Password Storage https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
- OWASP Forgot Password https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html
