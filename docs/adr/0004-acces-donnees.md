# ADR-0004 : Utiliser SQLAlchemy et Alembic pour l'accès aux données

**Statut :** Accepté

## Contexte

L'API FastAPI (voir ADR-0003) doit lire et écrire les données dans une base **PostgreSQL** : les utilisateurs, les ventes de garage, les items, les inscriptions, le panier et les commandes. Le schéma de données compte 35 tables liées entre elles (voir `schema-donnees.md`).

Deux besoins en découlent :

1. **Accéder aux données** à partir du code Python, sans écrire chaque requête et chaque conversion à la main ;
2. **Faire évoluer le schéma** au fil de la session (ajout de tables, de colonnes, de contraintes), sans perdre les données déjà présentes sur le serveur.

Les contraintes sont les suivantes :

- je suis le seul à développer le projet, et ce, pendant une session universitaire ;
- la base de données de développement (sur mon poste) et celle de production (sur le VPS) doivent rester identiques ;
- l'ADR-0003 signale le risque de mélanger du code asynchrone et synchrone.

## Décision

J'ai choisi **SQLAlchemy 2** pour l'accès aux données et **Alembic** pour les migrations.

### SQLAlchemy

SQLAlchemy est un ORM (_Object-Relational Mapping_) : chaque table est décrite par une classe Python, et chaque ligne devient un objet. C'est la référence en Python : il est mature, bien documenté et indépendant du _framework_ web.

J'ai aussi considéré :

- **SQLModel** : créé par l'auteur de FastAPI, il combine Pydantic et SQLAlchemy dans une seule classe. Une même classe sert donc à la fois de table et de schéma de validation. C'est intéressant, mais il est moins mature que SQLAlchemy, sur lequel il repose, et il suit ses nouvelles versions avec un certain retard. Avec 35 tables, je préfère m'appuyer directement sur l'outil de base et sa documentation.
- **SQL brut avec psycopg** : je contrôle chaque requête, mais je dois écrire moi-même toutes les requêtes et toutes les conversions entre lignes et objets. Avec le nombre de tables du schéma, ce serait beaucoup de code répétitif.

J'utilise SQLAlchemy en mode **synchrone** seulement. FastAPI exécute les routes synchrones dans un groupe de fils d'exécution (_thread pool_) : l'API reste donc capable de traiter plusieurs requêtes en même temps. Ce choix évite le mélange de code asynchrone et synchrone que l'ADR-0003 identifie comme un risque.

### Alembic

Alembic est l'outil de migrations conçu pour SQLAlchemy. Une migration est un script versionné qui fait passer la base d'une version du schéma à la suivante. Alembic peut générer ce script en comparant les classes Python avec la base existante.

J'ai aussi considéré les **scripts SQL écrits à la main**. C'est simple au départ, mais rien ne garantit que la base correspond au code, et il faut savoir soi-même quels scripts ont déjà été exécutés sur chaque base.

Bref, comme pour l'ADR-0002, ce choix applique le principe **YAGNI** : des outils standards et éprouvés, sans couche supplémentaire.

## Conséquences

### Positives

- **Schéma versionné** : chaque changement du schéma est un fichier dans Git. La base de développement et celle du VPS suivent exactement les mêmes étapes (`alembic upgrade head`).
- **Moins de code répétitif** : les requêtes courantes (lire, créer, modifier, supprimer) s'écrivent en Python, et SQLAlchemy produit le SQL.
- **Tests sans PostgreSQL** : SQLAlchemy permet de brancher les tests sur une base SQLite en mémoire. La suite de tests et le CI restent donc rapides.
- **Indépendance du _framework_** : les modèles ne dépendent pas de FastAPI. Ils pourraient être réutilisés ailleurs, par exemple dans un script d'import de données.

### Négatives

- **Deux classes par entité** : une classe SQLAlchemy pour la table et un modèle Pydantic pour l'API. C'est le principal avantage de SQLModel auquel je renonce.
- **Courbe d'apprentissage** : SQLAlchemy est vaste. Les sessions, les relations entre tables et le chargement des données liées demandent du temps à maîtriser.
- **Requêtes cachées** : un ORM peut générer des requêtes inefficaces sans que ce soit visible dans le code, par exemple une requête par item affiché (le problème « N+1 »). Il faudra surveiller les requêtes de la carte, qui affichera beaucoup de données.
- **Migrations à relire** : Alembic ne détecte pas tout (par exemple, le renommage d'une colonne ressemble à une suppression suivie d'un ajout). Chaque migration générée doit être relue avant d'être appliquée sur le VPS.

## Références

- _SQLAlchemy 2.0 Documentation_ : https://docs.sqlalchemy.org/en/20/
- _Alembic Documentation_ : https://alembic.sqlalchemy.org/
- _SQLModel_ : https://sqlmodel.tiangolo.com/
- _FastAPI : Concurrency and async / await_ : https://fastapi.tiangolo.com/async/
- Michael Nygard, _Decision record template_ : https://github.com/architecture-decision-record/architecture-decision-record/tree/main/locales/en-001/templates/decision-record-template-by-michael-nygard
