# ADR-0005 : Héberger l'application avec Docker Compose sur un VPS

**Statut :** Proposé

## Contexte

L'application est composée de trois parties : l'interface React (voir ADR-0001), l'API FastAPI (voir ADR-0003) et une base de données **PostgreSQL**, imposée par le cours. Ces trois parties doivent fonctionner à deux endroits :

- **en développement**, sur mon poste Windows ;
- **en production**, sur un serveur privé virtuel (VPS) loué chez OVHcloud : Ubuntu 26.04, 2 cœurs virtuels, 4 Go de mémoire et 40 Go de disque.

Les contraintes sont les suivantes :

- je suis le seul à développer et à administrer le projet, et ce, pendant une session universitaire ;
- mon poste (Windows) et le serveur (Ubuntu) sont des systèmes différents ;
- le VPS est exposé à Internet : chaque service installé doit être protégé ;
- le budget est limité au VPS déjà loué.

## Décision

J'ai choisi d'exécuter les services dans des **conteneurs Docker**, décrits dans des fichiers **Docker Compose**, à la fois en développement et en production.

Un conteneur regroupe un service et tout ce dont il a besoin pour fonctionner (bibliothèques, configuration) dans une image. La même image `postgres:17` tourne donc sur mon poste et sur le VPS. Docker Compose décrit l'ensemble des services dans un fichier YAML versionné dans Git (`docker-compose.yml`), et les démarre avec une seule commande (`docker compose up -d`).

Pour l'instant, seul PostgreSQL est conteneurisé. L'API, l'interface React et le serveur web qui gérera le HTTPS s'ajouteront au fichier Compose de production au moment du déploiement.

J'ai aussi considéré :

- **Installer les services directement sur le VPS** (`apt install postgresql`, puis l'API comme service _systemd_) : il y a moins de couches, mais l'installation se fait à la main, commande par commande, et rien ne garantit que mon poste Windows reproduit le serveur. Une mise à jour de PostgreSQL dépendrait aussi de la version offerte par Ubuntu.
- **Une plateforme gérée** (Render, Railway, ou une base de données gérée par OVHcloud) : il n'y a aucun serveur à administrer, ni de sauvegardes à configurer. Par contre, ces services s'ajoutent au coût du VPS déjà loué, et ils cachent l'infrastructure que je souhaite justement apprendre à gérer dans ce cours.

Bref, comme pour les ADR précédents, ce choix applique le principe **YAGNI** : Docker Compose suffit pour un seul serveur. Un orchestrateur comme Kubernetes, conçu pour gérer plusieurs serveurs, serait démesuré pour ce projet.

## Conséquences

### Positives

- **Même environnement partout** : la même image PostgreSQL tourne sur mon poste et sur le VPS. Un problème reproduit en développement l'est aussi en production.
- **Infrastructure versionnée** : la configuration des services est un fichier dans Git, révisé dans les PR comme le reste du code, plutôt qu'une suite de commandes à retenir.
- **Mises à jour simples** : changer de version de PostgreSQL revient à changer l'étiquette de l'image (`postgres:17`) et à redémarrer le service.
- **Données conservées** : les données de PostgreSQL sont stockées dans un volume Docker (`postgres-data`). Elles survivent au redémarrage et au remplacement du conteneur.
- **Redémarrage automatique** : avec `restart: unless-stopped`, les services repartent seuls après un redémarrage du VPS.

### Négatives

- **Docker contourne le pare-feu** : Docker écrit ses propres règles réseau, qui passent avant celles d'_ufw_. Un port publié par Docker (`"5432:5432"`) serait donc accessible depuis Internet, même si _ufw_ le bloque. Pour cette raison, PostgreSQL est lié à `127.0.0.1` seulement, et j'y accède depuis mon poste par un tunnel SSH. Chaque port publié doit être vérifié avec la même rigueur.
- **Un outil de plus à maîtriser** : images, conteneurs, volumes et réseaux s'ajoutent à la matière du cours. Un problème peut maintenant venir de l'application ou de sa configuration Docker.
- **Docker Desktop sous Windows** : il faut l'installer sur mon poste, et il consomme de la mémoire en arrière-plan.
- **Sauvegardes à ma charge** : contrairement à une plateforme gérée, rien ne sauvegarde la base automatiquement. Une copie régulière (`pg_dump`) conservée hors du VPS devra être mise en place avant d'y stocker de vraies données.

## Références

- _Docker Compose Documentation_ : https://docs.docker.com/compose/
- _Docker : Packet filtering and firewalls_ (Docker et _ufw_) : https://docs.docker.com/engine/network/packet-filtering-firewalls/
- _PostgreSQL : image officielle Docker_ : https://hub.docker.com/_/postgres
- Michael Nygard, _Decision record template_ : https://github.com/architecture-decision-record/architecture-decision-record/tree/main/locales/en-001/templates/decision-record-template-by-michael-nygard
