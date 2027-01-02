# inf-1410

Projet de session pour le cours d'initiation au génie logiciel (INF1410)

## Développement local

### Structure

```text
apps/api/                    API REST (FastAPI, SQLAlchemy, Alembic)
apps/web/                    Frontend (React, Vite, TypeScript)
libs/ventes-de-garage-core/  Logique métier partagée
docker-compose.yml           PostgreSQL et Mailpit (courriels) de développement
```

### Prérequis

- [uv](https://docs.astral.sh/uv/) (Python 3.12+)
- [Node.js](https://nodejs.org/) 22+
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (pour PostgreSQL)

### Démarrer

```bash
cp .env.example .env                  # une fois
uv sync                               # dépendances Python
(cd apps/web && npm install)          # dépendances du frontend

docker compose up -d                  # 1. PostgreSQL et Mailpit
(cd apps/api && uv run alembic upgrade head)   # 2. migrations
uv run python -m ventes_de_garage_api.seed     #    données fictives (facultatif)

uv run fastapi dev apps/api/src/ventes_de_garage_api/main.py   # 3. API : http://localhost:8000/api/docs
cd apps/web && npm run dev            # 4. frontend (autre terminal) : http://localhost:5173
```

La page d'accueil affiche l'état de l'API et de la base de données.

Pour gérer les régions, les ventes de garage et les rôles, il faut un administrateur. Créer d'abord un compte (`POST /api/auth/register`), puis :

```bash
uv run python -m ventes_de_garage_api.grant_admin courriel@example.com
```

En développement, les courriels (ex. mot de passe oublié) ne sont pas vraiment envoyés : Mailpit les affiche sur http://localhost:8025. Si le fichier `.env` existait déjà, y copier les variables `SMTP_*` de `.env.example`.

### Vérifications (mêmes que le CI)

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest --cov
(cd apps/web && npm run lint && npm run build)
```

## Vision client

### Qui est l'utilisateur?

#### Vendeur

J’ai de beaux produits à vendre, mais, malheureusement, j’habite dans un quartier peu fréquenté. J’ai installé une pancarte « Vente de garage » au coin de ma rue et publié sur plusieurs groupes Facebook de ventes de garage. Mais chaque année, c’est le même problème : peu de gens viennent acheter mes produits. Ce n’est pas un problème de qualité ou de diversité, mais bien de visibilité.

#### Acheteur

Le samedi matin, avec les cours de gymnastique des deux plus jeunes, le cours de natation du plus vieux, les siestes, etc. Je n’ai pas le temps d’aller parcourir l’ensemble des ventes de garage en espérant tomber sur la perle rare. Cependant, j’ai toujours apprécié l’exercice, mais ma nouvelle réalité ne me le permet plus.

### Quel problème l’application résout

1. La solution me permettra d'afficher mon domicile sur une carte au même titre que des personnes habitant au centre-ville. De ce fait, j'aurai la même visibilité qu’eux. De plus, avec l’aide de mots-clefs, mes objets à vendre pourront être accessibles à tous.
2. Avec une application dite centrale, cela me permettra de focaliser à un seul endroit. Effectivement, je n’aurai pas à mettre les objets dans sept groupes Facebook, dans l’espoir de rejoindre le plus grand nombre de personnes. Par le fait même, mes réseaux sociaux seront plus propres, moins de pollutions inutiles avec toutes les publications que ces groupes amènent.
3. En tant qu’acheteur, la solution me permettra également de retourner toutes les ventes de garages ayant des objets pouvant m’intéresser, connaître le nombre de ventes de garages dans mon quartier, dans un rayon de marche, etc.

Bref, la plateforme offrira un gain de temps considérable autant pour les acheteurs que pour les vendeurs

### Quelle est la solution envisagée?

La solution envisagée est une plateforme qui me permettra de lister mes objets mis en vente, de les catégoriser et d'afficher mon lieu de résidence sur une carte interactive. Je pourrai entrer en contact direct avec les acheteurs pour communiquer sur l’état des produits. Si je suis un acheteur, je pourrai voir des restaurants de la région participants sur la carte.

À la distinction de site déjà existant, la plateforme visera des événements précis de chaque ville. Donc, je pourrai m’inscrire aux fins de semaine de ma ville/région.

En tant que vendeur, je devrai m’inscrire et payer la transaction via stripe. Le montant ne sera pas exorbitant, mais il est là pour éviter tout vol d’identités/ résidence.

Le nom de domaine a été réservé : ventesdegarage.com!
