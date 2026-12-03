### 1.2 Diagramme entité-relation

```mermaid
erDiagram
    UTILISATEUR ||--o{ JETON_UTILISATEUR : "reçoit"
    UTILISATEUR ||--o{ UTILISATEUR_ROLE : "possède"
    ROLE ||--o{ UTILISATEUR_ROLE : "attribué par"
    VILLE |o--o{ UTILISATEUR_ROLE : "limite à"
    ROLE ||--o{ ROLE_PERMISSION : "regroupe"
    PERMISSION ||--o{ ROLE_PERMISSION : "incluse dans"
    UTILISATEUR ||--o{ VENTE_GARAGE : "organise (vendeur)"
    UTILISATEUR ||--o| COMPTE_STRIPE_VENDEUR : "reçoit l'argent sur"
    VILLE ||--o{ EVENEMENT : "accueille"
    EVENEMENT ||--o{ VENTE_GARAGE : "regroupe"
    VENTE_GARAGE ||--o{ OBJET : "contient"
    CATEGORIE ||--o{ OBJET : "classe"
    CATEGORIE |o--o{ CATEGORIE : "sous-catégorie de"
    OBJET ||--o{ PHOTO_OBJET : "illustré par"
    OBJET ||--o{ OBJET_MOT_CLE : ""
    MOT_CLE ||--o{ OBJET_MOT_CLE : ""

    UTILISATEUR ||--o{ PANIER : "remplit (acheteur)"
    PANIER ||--o{ PANIER_OBJET : ""
    OBJET ||--o{ PANIER_OBJET : ""
    UTILISATEUR ||--o{ COMMANDE : "passe (acheteur)"
    PANIER |o--o| COMMANDE : "devient"
    COMMANDE ||--|{ LIGNE_COMMANDE : "contient"
    OBJET ||--o{ LIGNE_COMMANDE : "est vendu dans"

    VENTE_GARAGE |o--o{ PAIEMENT : "inscription payée par"
    COMMANDE |o--o{ PAIEMENT : "payée par"
    INSCRIPTION_MARCHAND |o--o{ PAIEMENT : "forfait payé par"
    UTILISATEUR ||--o{ PAIEMENT : "effectue (payeur)"
    PAIEMENT ||--o{ REMBOURSEMENT : "remboursé par"
    PAIEMENT ||--o{ TRANSFERT_VENDEUR : "réparti en"
    UTILISATEUR ||--o{ TRANSFERT_VENDEUR : "reçoit (vendeur)"
    COMMANDE ||--o{ TRANSFERT_VENDEUR : ""

    OBJET ||--o{ CONVERSATION : "fait l'objet de"
    UTILISATEUR ||--o{ CONVERSATION : "amorce (acheteur)"
    CONVERSATION ||--o{ MESSAGE : "contient"
    UTILISATEUR ||--o{ MESSAGE : "envoie"
    UTILISATEUR ||--o{ MARCHAND : "gère (propriétaire)"
    VILLE ||--o{ MARCHAND : "situe"
    MARCHAND ||--o{ INSCRIPTION_MARCHAND : "s'inscrit"
    EVENEMENT ||--o{ INSCRIPTION_MARCHAND : "accueille"
    FORFAIT_MARCHAND ||--o{ INSCRIPTION_MARCHAND : "choisi pour"

    UTILISATEUR ||--o{ FAVORI_OBJET : ""
    OBJET ||--o{ FAVORI_OBJET : ""
    UTILISATEUR ||--o{ FAVORI_VENTE_GARAGE : ""
    VENTE_GARAGE ||--o{ FAVORI_VENTE_GARAGE : ""
    UTILISATEUR ||--o{ ALERTE_RECHERCHE : "enregistre"
    CATEGORIE |o--o{ ALERTE_RECHERCHE : "filtre"
    UTILISATEUR ||--o{ NOTIFICATION : "reçoit"
    COMMANDE ||--o{ EVALUATION : "permet"
    UTILISATEUR ||--o{ EVALUATION : "écrit (acheteur)"
    UTILISATEUR ||--o{ EVALUATION : "reçoit (vendeur)"
    UTILISATEUR ||--o{ SIGNALEMENT : "fait (auteur)"
    UTILISATEUR |o--o{ SIGNALEMENT : "traite (admin)"

    UTILISATEUR {
        bigint id PK
        varchar courriel UK
        timestamptz courriel_verifie_le
        varchar mot_de_passe_hash
        timestamptz date_modif_mot_de_passe
        varchar prenom
        varchar nom
        varchar telephone
        varchar stripe_customer_id UK
        timestamptz date_creation
        timestamptz date_suppression
    }
    ROLE {
        bigint id PK
        varchar code UK
        varchar nom
        text description
    }
    PERMISSION {
        bigint id PK
        varchar code UK
        text description
    }
    ROLE_PERMISSION {
        bigint role_id PK, FK
        bigint permission_id PK, FK
    }
    UTILISATEUR_ROLE {
        bigint id PK
        bigint utilisateur_id FK
        bigint role_id FK
        bigint ville_id FK
        bigint attribue_par_id FK
        timestamptz date_attribution
    }
    JETON_UTILISATEUR {
        bigint id PK
        bigint utilisateur_id FK
        varchar type
        varchar jeton_hash UK
        timestamptz date_expiration
        timestamptz date_utilisation
        timestamptz date_creation
    }
    COMPTE_STRIPE_VENDEUR {
        bigint utilisateur_id PK, FK
        varchar stripe_account_id UK
        boolean paiements_actives
        boolean versements_actives
        boolean informations_completes
        timestamptz date_creation
        timestamptz date_maj
    }
    VILLE {
        bigint id PK
        varchar nom
        char province
    }
    EVENEMENT {
        bigint id PK
        bigint ville_id FK
        varchar titre
        date date_debut
        date date_fin
        integer prix_inscription_cents
        varchar statut
    }
    VENTE_GARAGE {
        bigint id PK
        bigint vendeur_id FK
        bigint evenement_id FK
        varchar adresse
        varchar code_postal
        numeric latitude
        numeric longitude
        text description
        time heure_ouverture
        time heure_fermeture
        varchar statut
        timestamptz date_creation
    }
    CATEGORIE {
        bigint id PK
        bigint parent_id FK
        varchar nom UK
    }
    OBJET {
        bigint id PK
        bigint vente_garage_id FK
        bigint categorie_id FK
        varchar titre
        text description
        integer prix_cents
        varchar etat
        varchar statut
        varchar mode_vente
        integer prix_vente_cents
        timestamptz date_vente
        timestamptz date_creation
    }
    PHOTO_OBJET {
        bigint id PK
        bigint objet_id FK
        varchar url
        smallint ordre
    }
    MOT_CLE {
        bigint id PK
        varchar libelle UK
    }
    OBJET_MOT_CLE {
        bigint objet_id PK, FK
        bigint mot_cle_id PK, FK
    }
    PANIER {
        bigint id PK
        bigint acheteur_id FK
        varchar statut
        timestamptz date_creation
        timestamptz date_maj
    }
    PANIER_OBJET {
        bigint panier_id PK, FK
        bigint objet_id PK, FK
        timestamptz date_ajout
    }
    COMMANDE {
        bigint id PK
        bigint acheteur_id FK
        bigint panier_id FK, UK
        integer sous_total_cents
        integer frais_service_cents
        integer tps_cents
        integer tvq_cents
        integer total_cents
        char devise
        varchar statut
        timestamptz date_creation
        timestamptz date_paiement
    }
    LIGNE_COMMANDE {
        bigint id PK
        bigint commande_id FK
        bigint objet_id FK
        varchar titre_objet
        integer prix_cents
        varchar statut_retrait
    }
    PAIEMENT {
        bigint id PK
        varchar type
        bigint vente_garage_id FK
        bigint commande_id FK
        bigint inscription_marchand_id FK
        bigint payeur_id FK
        varchar stripe_checkout_session_id UK
        varchar stripe_payment_intent_id UK
        varchar stripe_charge_id
        integer montant_avant_taxes_cents
        integer tps_cents
        integer tvq_cents
        integer montant_cents
        integer frais_stripe_cents
        char devise
        varchar statut
        varchar code_erreur
        timestamptz date_creation
        timestamptz date_maj
    }
    REMBOURSEMENT {
        bigint id PK
        bigint paiement_id FK
        varchar stripe_refund_id UK
        integer montant_cents
        varchar raison
        varchar statut
        timestamptz date_creation
    }
    TRANSFERT_VENDEUR {
        bigint id PK
        bigint paiement_id FK
        bigint commande_id FK
        bigint vendeur_id FK
        varchar stripe_transfer_id UK
        integer montant_brut_cents
        integer commission_cents
        integer montant_net_cents
        varchar statut
        timestamptz date_creation
    }
    EVENEMENT_STRIPE {
        bigint id PK
        varchar stripe_event_id UK
        varchar type
        jsonb donnees
        varchar statut
        text erreur
        timestamptz date_reception
        timestamptz date_traitement
    }
    CONVERSATION {
        bigint id PK
        bigint objet_id FK
        bigint acheteur_id FK
        timestamptz date_creation
    }
    MESSAGE {
        bigint id PK
        bigint conversation_id FK
        bigint expediteur_id FK
        text contenu
        timestamptz date_envoi
        timestamptz date_lecture
    }
    MARCHAND {
        bigint id PK
        bigint proprietaire_id FK
        bigint ville_id FK
        varchar nom
        varchar type
        text description
        varchar neq UK
        varchar adresse
        numeric latitude
        numeric longitude
        varchar telephone
        varchar courriel
        varchar site_web
        varchar logo_url
        varchar statut
        timestamptz date_creation
    }
    FORFAIT_MARCHAND {
        bigint id PK
        varchar nom UK
        text description
        integer prix_cents
        boolean mise_en_avant
        smallint nb_offres_max
        boolean actif
    }
    INSCRIPTION_MARCHAND {
        bigint id PK
        bigint marchand_id FK
        bigint evenement_id FK
        bigint forfait_id FK
        integer prix_cents
        varchar offre
        varchar statut
        timestamptz date_creation
    }
    TAUX_TAXE {
        bigint id PK
        varchar code
        numeric taux
        date date_debut
        date date_fin
    }
    FAVORI_OBJET {
        bigint utilisateur_id PK, FK
        bigint objet_id PK, FK
        timestamptz date_ajout
    }
    FAVORI_VENTE_GARAGE {
        bigint utilisateur_id PK, FK
        bigint vente_garage_id PK, FK
        timestamptz date_ajout
    }
    ALERTE_RECHERCHE {
        bigint id PK
        bigint utilisateur_id FK
        varchar mots_cles
        bigint categorie_id FK
        numeric latitude
        numeric longitude
        numeric rayon_km
        integer prix_max_cents
        boolean active
        timestamptz date_dernier_envoi
        timestamptz date_creation
    }
    NOTIFICATION {
        bigint id PK
        bigint utilisateur_id FK
        varchar type
        varchar titre
        text contenu
        varchar lien
        timestamptz date_lecture
        timestamptz date_envoi_courriel
        timestamptz date_creation
    }
    EVALUATION {
        bigint id PK
        bigint commande_id FK
        bigint auteur_id FK
        bigint vendeur_id FK
        smallint note
        text commentaire
        text reponse_vendeur
        varchar statut
        timestamptz date_creation
    }
    SIGNALEMENT {
        bigint id PK
        bigint auteur_id FK
        varchar type_cible
        bigint objet_id FK
        bigint vente_garage_id FK
        bigint marchand_id FK
        bigint message_id FK
        bigint evaluation_id FK
        bigint utilisateur_cible_id FK
        varchar motif
        text description
        varchar statut
        bigint traite_par_id FK
        text decision
        timestamptz date_creation
        timestamptz date_traitement
    }
```

`EVENEMENT_STRIPE` et `TAUX_TAXE` n'ont pas de relation : le premier est un journal des webhooks reçus (voir 5.5), le second une table de référence des taux de taxes (voir 5.6). Pour garder le diagramme lisible, les liens de `SIGNALEMENT` vers les éléments signalés (objet, vente, marchand, message, évaluation, utilisateur) n'y sont pas dessinés. Ils sont décrits en 7.5.

---

## 2. Comptes, événements et inscriptions

### 2.1 `utilisateur`

Toute personne qui a un compte. Il n'y a **pas** de table séparée pour les vendeurs, les acheteurs et les marchands : une même personne peut acheter un samedi et vendre l'année suivante. Un utilisateur est « vendeur » dès qu'il possède une `vente_garage`, « acheteur » dès qu'il remplit un `panier` ou ouvre une `conversation`, et « propriétaire de commerce » dès qu'il gère un `marchand`. Ces rôles-là découlent des données et n'ont pas besoin d'être attribués. Les responsabilités de gestion, elles, sont attribuées explicitement (voir 2.3).

| Champ                     | Type         | Contraintes              | Description                                                                                                                                                                                                                                                              |
| ------------------------- | ------------ | ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `id`                      | BIGINT       | PK                       | Identifiant.                                                                                                                                                                                                                                                             |
| `courriel`                | VARCHAR(255) | UQ, NOT NULL             | Sert d'identifiant de connexion. Stocké en minuscules.                                                                                                                                                                                                                   |
| `courriel_verifie_le`     | TIMESTAMPTZ  | NULL                     | Moment où l'utilisateur a cliqué le lien de vérification. `NULL` = courriel pas encore vérifié. On exige un courriel vérifié avant de pouvoir payer ou publier, sinon le lien de réinitialisation pourrait partir vers une adresse qui n'appartient pas à l'utilisateur. |
| `mot_de_passe_hash`       | VARCHAR(255) | NOT NULL                 | Empreinte du mot de passe (ex. bcrypt ou argon2). Le mot de passe en clair n'est jamais stocké.                                                                                                                                                                          |
| `date_modif_mot_de_passe` | TIMESTAMPTZ  | NOT NULL, défaut `now()` | Dernier changement du mot de passe. Une session ouverte avant cette date est refusée, ce qui déconnecte partout l'utilisateur après une réinitialisation.                                                                                                                |
| `prenom`                  | VARCHAR(100) | NOT NULL                 |                                                                                                                                                                                                                                                                          |
| `nom`                     | VARCHAR(100) | NOT NULL                 |                                                                                                                                                                                                                                                                          |
| `telephone`               | VARCHAR(20)  | NULL                     | Facultatif.                                                                                                                                                                                                                                                              |
| `stripe_customer_id`      | VARCHAR(255) | UQ, NULL                 | Identifiant du client Stripe (`cus_...`), créé au premier paiement. Il évite de recréer un client Stripe à chaque achat et permet de lui retrouver ses cartes enregistrées. `NULL` tant que l'utilisateur n'a jamais payé.                                               |
| `date_creation`           | TIMESTAMPTZ  | NOT NULL, défaut `now()` |                                                                                                                                                                                                                                                                          |
| `date_suppression`        | TIMESTAMPTZ  | NULL                     | Moment où l'utilisateur a demandé la suppression de son compte. `NULL` = compte actif.                                                                                                                                                                                   |

#### Suppression de compte (Loi 25)

La loi québécoise sur la protection des renseignements personnels (Loi 25) permet à une personne de faire supprimer ses renseignements. Or le modèle ne supprime jamais les objets, les commandes ni les paiements, parce qu'ils forment l'historique des autres utilisateurs et que les transactions doivent être conservées pour des raisons fiscales. On **anonymise** donc le compte au lieu de supprimer la ligne :

1. `date_suppression` reçoit la date du jour.
2. Les renseignements personnels sont effacés : `prenom` et `nom` deviennent « Utilisateur supprimé », `telephone` devient `NULL`, `courriel` est remplacé par une valeur unique qui ne mène nulle part (ex. `supprime-1234@invalide.local`), et `mot_de_passe_hash` par une valeur qui ne correspond à aucun mot de passe. Le compte ne peut donc plus servir à se connecter.
3. Les données liées au compte sont supprimées : jetons, rôles attribués, favoris, alertes, notifications et panier actif.
4. Les ventes de garage à venir sont annulées et les objets encore disponibles passent à `retire`.
5. Les messages, les commandes, les paiements et les évaluations sont conservés, mais l'auteur s'affiche comme « Utilisateur supprimé ».
6. Le client Stripe est supprimé par l'API Stripe. `stripe_customer_id` devient `NULL`.

Les vues et les requêtes de l'application excluent les comptes dont `date_suppression` n'est pas `NULL`.

### 2.2 `jeton_utilisateur`

Les jetons à usage unique envoyés par courriel : le lien « Mot de passe oublié » et le lien de vérification du courriel à la création du compte.

| Champ              | Type        | Contraintes                                          | Description                                                                                                                                                                                                        |
| ------------------ | ----------- | ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `id`               | BIGINT      | PK                                                   |                                                                                                                                                                                                                    |
| `utilisateur_id`   | BIGINT      | FK → `utilisateur.id`, NOT NULL, `ON DELETE CASCADE` |                                                                                                                                                                                                                    |
| `type`             | VARCHAR(30) | NOT NULL                                             | `reinitialisation_mot_de_passe` ou `verification_courriel`.                                                                                                                                                        |
| `jeton_hash`       | VARCHAR(64) | UQ, NOT NULL                                         | Empreinte SHA-256 du jeton. Le jeton lui-même (une valeur aléatoire d'au moins 32 octets) n'existe que dans le lien envoyé par courriel. Quelqu'un qui lirait la base de données ne pourrait donc pas s'en servir. |
| `date_expiration`  | TIMESTAMPTZ | NOT NULL                                             | Durée courte : 1 heure pour une réinitialisation, 24 heures pour une vérification.                                                                                                                                 |
| `date_utilisation` | TIMESTAMPTZ | NULL                                                 | `NULL` = pas encore utilisé. Un jeton déjà utilisé est refusé.                                                                                                                                                     |
| `date_creation`    | TIMESTAMPTZ | NOT NULL, défaut `now()`                             |                                                                                                                                                                                                                    |

Déroulement d'une réinitialisation de mot de passe :

1. L'utilisateur entre son courriel. Si le compte existe, on crée un jeton et on envoie le lien. **La page affiche le même message dans tous les cas** (« Si ce courriel existe, un lien vous a été envoyé »), pour ne pas révéler quels courriels ont un compte.
2. Pour limiter les abus, on refuse une nouvelle demande s'il existe déjà trois jetons du même utilisateur créés dans la dernière heure (compte sur `date_creation`).
3. Quand l'utilisateur ouvre le lien, on calcule l'empreinte du jeton reçu et on cherche un `jeton_hash` correspondant, non expiré et non utilisé.
4. Le nouveau mot de passe remplace `mot_de_passe_hash`. On met à jour `date_modif_mot_de_passe`, on remplit `date_utilisation` et on invalide les autres jetons de réinitialisation encore ouverts pour cet utilisateur.

Les jetons expirés peuvent être supprimés par une tâche de nettoyage périodique.

### 2.3 Rôles et permissions : `role`, `permission`, `role_permission`, `utilisateur_role`

Les tâches de gestion sont confiées à des personnes différentes : un responsable organise les événements de sa ville, un modérateur traite les signalements, un administrateur gère la plateforme. Un simple booléen « est administrateur » ne permet pas de faire cette distinction. On utilise donc un **contrôle d'accès par rôles** :

- une **permission** est une action précise (ex. `traiter_signalements`);
- un **rôle** regroupe des permissions (ex. le rôle `moderateur`);
- un utilisateur reçoit un ou plusieurs rôles, avec une **portée** facultative : une ville précise ou toute la plateforme.

L'application vérifie toujours une **permission**, jamais un nom de rôle. On peut ainsi modifier ce qu'un rôle permet de faire sans changer le code.

`permission` :

| Champ         | Type        | Contraintes  | Description                                              |
| ------------- | ----------- | ------------ | -------------------------------------------------------- |
| `id`          | BIGINT      | PK           |                                                          |
| `code`        | VARCHAR(50) | UQ, NOT NULL | Identifiant utilisé par le code, ex. `gerer_evenements`. |
| `description` | TEXT        | NULL         | Ce que la permission autorise.                           |

`role` :

| Champ         | Type         | Contraintes  | Description                                                   |
| ------------- | ------------ | ------------ | ------------------------------------------------------------- |
| `id`          | BIGINT       | PK           |                                                               |
| `code`        | VARCHAR(50)  | UQ, NOT NULL | Ex. `administrateur`, `responsable_evenements`, `moderateur`. |
| `nom`         | VARCHAR(100) | NOT NULL     | Nom affiché, ex. « Responsable des événements ».              |
| `description` | TEXT         | NULL         | Responsabilités du rôle.                                      |

`role_permission` (table d'association, clé primaire composée) :

| Champ           | Type   | Contraintes                                   | Description |
| --------------- | ------ | --------------------------------------------- | ----------- |
| `role_id`       | BIGINT | PK, FK → `role.id`, `ON DELETE CASCADE`       |             |
| `permission_id` | BIGINT | PK, FK → `permission.id`, `ON DELETE CASCADE` |             |

`utilisateur_role` : l'attribution d'un rôle à un utilisateur.

| Champ              | Type        | Contraintes                                          | Description                                                                                                                                        |
| ------------------ | ----------- | ---------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `id`               | BIGINT      | PK                                                   |                                                                                                                                                    |
| `utilisateur_id`   | BIGINT      | FK → `utilisateur.id`, NOT NULL, `ON DELETE CASCADE` | Personne qui reçoit le rôle.                                                                                                                       |
| `role_id`          | BIGINT      | FK → `role.id`, NOT NULL                             |                                                                                                                                                    |
| `ville_id`         | BIGINT      | FK → `ville.id`, NULL                                | Portée du rôle. `NULL` = toute la plateforme. Ex. un responsable des événements de Trois-Rivières ne peut gérer que les événements de cette ville. |
| `attribue_par_id`  | BIGINT      | FK → `utilisateur.id`, NULL                          | Qui a attribué le rôle, pour la traçabilité. `NULL` pour le premier administrateur, créé à l'installation.                                         |
| `date_attribution` | TIMESTAMPTZ | NOT NULL, défaut `now()`                             |                                                                                                                                                    |

Contrainte : `UNIQUE NULLS NOT DISTINCT (utilisateur_id, role_id, ville_id)`. On ne peut pas attribuer deux fois le même rôle avec la même portée. L'option `NULLS NOT DISTINCT` (PostgreSQL 15 et plus) traite deux portées `NULL` comme identiques : sans elle, on pourrait attribuer deux fois le même rôle « toute la plateforme ». C'est aussi pour cette raison que la table a son propre `id` plutôt qu'une clé primaire composée, puisqu'une colonne de clé primaire ne peut pas être `NULL`.

Rôles et permissions de départ (ce sont des données, modifiables sans changer le schéma) :

| Permission                 | `administrateur` | `responsable_evenements` | `moderateur` |
| -------------------------- | ---------------- | ------------------------ | ------------ |
| `gerer_villes`             | ✅               |                          |              |
| `gerer_evenements`         | ✅               | ✅ (sa ville)            |              |
| `valider_marchands`        | ✅               | ✅ (sa ville)            |              |
| `traiter_signalements`     | ✅               |                          | ✅           |
| `masquer_evaluations`      | ✅               |                          | ✅           |
| `gerer_forfaits`           | ✅               |                          |              |
| `gerer_taxes`              | ✅               |                          |              |
| `gerer_roles`              | ✅               |                          |              |
| `effectuer_remboursements` | ✅               |                          |              |

Vérifier si un utilisateur a une permission pour une ville donnée :

```sql
SELECT EXISTS (
  SELECT 1
  FROM utilisateur_role ur
  JOIN role_permission rp ON rp.role_id = ur.role_id
  JOIN permission p       ON p.id = rp.permission_id
  WHERE ur.utilisateur_id = :utilisateur
    AND p.code = 'gerer_evenements'
    AND (ur.ville_id IS NULL OR ur.ville_id = :ville)
);
```

### 2.4 `ville`

Les villes ou régions où la plateforme organise des événements.

| Champ      | Type         | Contraintes | Description                  |
| ---------- | ------------ | ----------- | ---------------------------- |
| `id`       | BIGINT       | PK          |                              |
| `nom`      | VARCHAR(100) | NOT NULL    | Ex. « Trois-Rivières ».      |
| `province` | CHAR(2)      | NOT NULL    | Code de province (ex. `QC`). |

Contrainte : `UQ (nom, province)`, parce que deux villes du même nom peuvent exister dans des provinces différentes.

### 2.5 `evenement`

Une fin de semaine de ventes de garage dans une ville. C'est ce qui distingue la plateforme des sites existants : les vendeurs s'inscrivent à un événement précis. Les événements sont créés et gérés par les utilisateurs qui ont la permission `gerer_evenements` pour cette ville (voir 2.3).

| Champ                    | Type         | Contraintes               | Description                                                                                                                |
| ------------------------ | ------------ | ------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| `id`                     | BIGINT       | PK                        |                                                                                                                            |
| `ville_id`               | BIGINT       | FK → `ville.id`, NOT NULL | Ville où se tient l'événement.                                                                                             |
| `titre`                  | VARCHAR(150) | NOT NULL                  | Ex. « Ventes de garage du printemps 2027 ».                                                                                |
| `date_debut`             | DATE         | NOT NULL                  |                                                                                                                            |
| `date_fin`               | DATE         | NOT NULL                  | `CHECK (date_fin >= date_debut)`.                                                                                          |
| `prix_inscription_cents` | INTEGER      | NOT NULL, `CHECK (>= 0)`  | Frais que le vendeur paie pour s'inscrire. Le montant est défini par événement, il peut donc varier d'une ville à l'autre. |
| `statut`                 | VARCHAR(20)  | NOT NULL                  | `planifie`, `inscriptions_ouvertes`, `en_cours`, `termine`, `annule`.                                                      |

### 2.6 `vente_garage`

L'inscription d'un vendeur à un événement, avec l'adresse qui s'affichera sur la carte interactive.

| Champ             | Type         | Contraintes                     | Description                                                        |
| ----------------- | ------------ | ------------------------------- | ------------------------------------------------------------------ |
| `id`              | BIGINT       | PK                              |                                                                    |
| `vendeur_id`      | BIGINT       | FK → `utilisateur.id`, NOT NULL | Utilisateur qui organise la vente.                                 |
| `evenement_id`    | BIGINT       | FK → `evenement.id`, NOT NULL   | Événement auquel la vente est inscrite.                            |
| `adresse`         | VARCHAR(255) | NOT NULL                        | Adresse civique de la vente.                                       |
| `code_postal`     | VARCHAR(7)   | NOT NULL                        | Ex. `G9A 5H7`.                                                     |
| `latitude`        | NUMERIC(9,6) | NOT NULL                        | Position sur la carte, calculée à partir de l'adresse (géocodage). |
| `longitude`       | NUMERIC(9,6) | NOT NULL                        |                                                                    |
| `description`     | TEXT         | NULL                            | Présentation libre de la vente.                                    |
| `heure_ouverture` | TIME         | NULL                            | Heures d'accueil des acheteurs.                                    |
| `heure_fermeture` | TIME         | NULL                            |                                                                    |
| `statut`          | VARCHAR(20)  | NOT NULL                        | `en_attente_paiement`, `publiee`, `annulee`.                       |
| `date_creation`   | TIMESTAMPTZ  | NOT NULL, défaut `now()`        |                                                                    |

Contraintes et règles :

- `UQ (vendeur_id, evenement_id)` : un vendeur ne s'inscrit qu'une fois au même événement.
- Une vente passe à `publiee`, et apparaît sur la carte, seulement quand un `paiement` de type `inscription` qui lui est lié a le statut `reussi`.
- Index sur `(latitude, longitude)` pour les recherches du type « ventes dans un rayon de marche ». Avec l'extension PostGIS, on remplacerait ces deux champs par une seule colonne `geography(Point)` et on utiliserait `ST_DWithin` pour la recherche par rayon.

---

## 3. Catalogue

### 3.1 `categorie`

Classement des objets (ex. Meubles, Jouets, Vêtements > Enfants).

| Champ       | Type         | Contraintes               | Description                                              |
| ----------- | ------------ | ------------------------- | -------------------------------------------------------- |
| `id`        | BIGINT       | PK                        |                                                          |
| `parent_id` | BIGINT       | FK → `categorie.id`, NULL | Catégorie parente. `NULL` = catégorie de premier niveau. |
| `nom`       | VARCHAR(100) | UQ, NOT NULL              |                                                          |

La relation de la table vers elle-même permet d'avoir des sous-catégories sans fixer le nombre de niveaux.

### 3.2 `objet`

Un article mis en vente. Chaque objet de vente de garage est unique : il n'y a pas de quantité en stock.

| Champ              | Type         | Contraintes                      | Description                                                                                                                                                                            |
| ------------------ | ------------ | -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `id`               | BIGINT       | PK                               |                                                                                                                                                                                        |
| `vente_garage_id`  | BIGINT       | FK → `vente_garage.id`, NOT NULL | Vente où l'objet est offert. Le vendeur se retrouve par cette vente, il n'est donc pas répété ici.                                                                                     |
| `categorie_id`     | BIGINT       | FK → `categorie.id`, NOT NULL    |                                                                                                                                                                                        |
| `titre`            | VARCHAR(150) | NOT NULL                         | Ex. « Vélo pour enfant 16 po ».                                                                                                                                                        |
| `description`      | TEXT         | NULL                             |                                                                                                                                                                                        |
| `prix_cents`       | INTEGER      | NULL, `CHECK (>= 0)`             | `NULL` = prix à discuter. Un objet sans prix ne peut pas être ajouté au panier. On le négocie par `conversation`.                                                                      |
| `etat`             | VARCHAR(20)  | NOT NULL                         | État physique : `neuf`, `comme_neuf`, `bon`, `usage`, `a_reparer`.                                                                                                                     |
| `statut`           | VARCHAR(20)  | NOT NULL, défaut `disponible`    | `disponible`, `reserve` (dans une commande en attente de paiement), `vendu`, `retire` (le vendeur l'a enlevé).                                                                         |
| `mode_vente`       | VARCHAR(20)  | NULL                             | `en_ligne` (payé par une commande) ou `sur_place` (le vendeur l'a marqué vendu lui-même, par exemple après une négociation par conversation). `NULL` tant que l'objet n'est pas vendu. |
| `prix_vente_cents` | INTEGER      | NULL, `CHECK (>= 0)`             | Prix final réellement obtenu. En ligne, copié de `ligne_commande.prix_cents`. Sur place, saisi par le vendeur (il peut différer du prix affiché).                                      |
| `date_vente`       | TIMESTAMPTZ  | NULL                             | Moment de la vente : confirmation du paiement Stripe ou saisie par le vendeur.                                                                                                         |
| `date_creation`    | TIMESTAMPTZ  | NOT NULL, défaut `now()`         |                                                                                                                                                                                        |

Contrainte : `CHECK ((statut = 'vendu') = (mode_vente IS NOT NULL AND date_vente IS NOT NULL))`. Les champs de vente sont remplis si et seulement si l'objet est vendu.

Un objet n'est jamais supprimé physiquement, puisqu'il fait partie de l'historique des ventes et peut figurer dans une commande. Le vendeur le passe plutôt au statut `retire`. Un index de recherche plein texte sur `titre` et `description` complète la recherche par mots-clés.

### 3.3 `photo_objet`

Photos d'un objet.

| Champ      | Type         | Contraintes                                    | Description                                                                                                   |
| ---------- | ------------ | ---------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| `id`       | BIGINT       | PK                                             |                                                                                                               |
| `objet_id` | BIGINT       | FK → `objet.id`, NOT NULL, `ON DELETE CASCADE` |                                                                                                               |
| `url`      | VARCHAR(500) | NOT NULL                                       | Emplacement du fichier dans le stockage d'images. Les images elles-mêmes ne sont pas dans la base de données. |
| `ordre`    | SMALLINT     | NOT NULL, défaut `0`                           | Ordre d'affichage. La photo d'ordre 0 sert de vignette.                                                       |

### 3.4 `mot_cle` et `objet_mot_cle`

Les mots-clés rendent les objets « accessibles à tous » par la recherche. Un objet a plusieurs mots-clés et un mot-clé s'applique à plusieurs objets : c'est une relation **plusieurs à plusieurs**, qu'on représente avec une table d'association.

`mot_cle` :

| Champ     | Type        | Contraintes  | Description                                                                                           |
| --------- | ----------- | ------------ | ----------------------------------------------------------------------------------------------------- |
| `id`      | BIGINT      | PK           |                                                                                                       |
| `libelle` | VARCHAR(50) | UQ, NOT NULL | Stocké en minuscules et sans espaces superflus, pour que « Lego » et « lego » soient le même mot-clé. |

`objet_mot_cle` :

| Champ        | Type   | Contraintes                              | Description |
| ------------ | ------ | ---------------------------------------- | ----------- |
| `objet_id`   | BIGINT | PK, FK → `objet.id`, `ON DELETE CASCADE` |             |
| `mot_cle_id` | BIGINT | PK, FK → `mot_cle.id`                    |             |

La clé primaire composée `(objet_id, mot_cle_id)` empêche d'associer deux fois le même mot-clé à un objet.

---

## 4. Panier et commandes

Le panier et la commande sont deux tables distinctes :

- le **panier** est temporaire et modifiable : l'acheteur ajoute et retire des objets, et les prix affichés sont ceux du moment;
- la **commande** est figée au moment de payer : elle garde une copie des prix et des titres, même si le vendeur modifie l'objet par la suite. C'est elle qui sert de preuve d'achat.

### 4.1 `panier`

| Champ           | Type        | Contraintes                     | Description                                                                                    |
| --------------- | ----------- | ------------------------------- | ---------------------------------------------------------------------------------------------- |
| `id`            | BIGINT      | PK                              |                                                                                                |
| `acheteur_id`   | BIGINT      | FK → `utilisateur.id`, NOT NULL | Propriétaire du panier.                                                                        |
| `statut`        | VARCHAR(20) | NOT NULL, défaut `actif`        | `actif`, `converti` (transformé en commande), `abandonne`.                                     |
| `date_creation` | TIMESTAMPTZ | NOT NULL, défaut `now()`        |                                                                                                |
| `date_maj`      | TIMESTAMPTZ | NOT NULL, défaut `now()`        | Dernier ajout ou retrait. Permet de marquer `abandonne` les paniers inactifs depuis longtemps. |

Contrainte : index unique partiel `UNIQUE (acheteur_id) WHERE statut = 'actif'`, pour qu'un acheteur n'ait qu'**un seul panier actif** à la fois tout en gardant l'historique de ses anciens paniers.

### 4.2 `panier_objet`

Les objets placés dans un panier.

| Champ        | Type        | Contraintes                               | Description |
| ------------ | ----------- | ----------------------------------------- | ----------- |
| `panier_id`  | BIGINT      | PK, FK → `panier.id`, `ON DELETE CASCADE` |             |
| `objet_id`   | BIGINT      | PK, FK → `objet.id`                       |             |
| `date_ajout` | TIMESTAMPTZ | NOT NULL, défaut `now()`                  |             |

Règles :

- La clé primaire composée empêche d'ajouter deux fois le même objet. Il n'y a pas de champ quantité, puisque chaque objet est unique.
- On ne peut ajouter qu'un objet `disponible`, qui a un prix et dont l'acheteur n'est pas le vendeur (règles applicatives).
- Un objet peut se trouver dans le panier de plusieurs acheteurs en même temps. Le premier qui passe à la caisse le réserve (voir 4.3).

### 4.3 `commande`

Créée quand l'acheteur passe à la caisse.

| Champ                 | Type        | Contraintes                     | Description                                                                                                         |
| --------------------- | ----------- | ------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| `id`                  | BIGINT      | PK                              | Sert aussi de numéro de commande affiché à l'acheteur.                                                              |
| `acheteur_id`         | BIGINT      | FK → `utilisateur.id`, NOT NULL |                                                                                                                     |
| `panier_id`           | BIGINT      | FK → `panier.id`, UQ, NULL      | Panier d'origine. Un panier ne donne qu'une commande.                                                               |
| `sous_total_cents`    | INTEGER     | NOT NULL, `CHECK (>= 0)`        | Somme des `ligne_commande.prix_cents`.                                                                              |
| `frais_service_cents` | INTEGER     | NOT NULL, défaut `0`            | Frais de service ajoutés par la plateforme, s'il y a lieu.                                                          |
| `tps_cents`           | INTEGER     | NOT NULL, défaut `0`            | TPS calculée sur les frais de service seulement (voir 5.6).                                                         |
| `tvq_cents`           | INTEGER     | NOT NULL, défaut `0`            | TVQ calculée sur les frais de service seulement.                                                                    |
| `total_cents`         | INTEGER     | NOT NULL                        | `CHECK (total_cents = sous_total_cents + frais_service_cents + tps_cents + tvq_cents)`. Montant envoyé à Stripe.    |
| `devise`              | CHAR(3)     | NOT NULL, défaut `CAD`          | Code ISO 4217.                                                                                                      |
| `statut`              | VARCHAR(20) | NOT NULL                        | `en_attente_paiement`, `payee`, `annulee` (paiement abandonné ou expiré), `remboursee`, `partiellement_remboursee`. |
| `date_creation`       | TIMESTAMPTZ | NOT NULL, défaut `now()`        |                                                                                                                     |
| `date_paiement`       | TIMESTAMPTZ | NULL                            | Moment où Stripe a confirmé le paiement.                                                                            |

Déroulement :

1. À la création de la commande, chaque objet passe de `disponible` à `reserve` dans la même transaction SQL (`UPDATE objet SET statut = 'reserve' WHERE id = ? AND statut = 'disponible'`). Si un objet n'est plus disponible, la commande est refusée. Deux acheteurs ne peuvent donc pas payer le même objet.
2. Quand Stripe confirme le paiement (webhook `checkout.session.completed`), la commande passe à `payee`. Les objets passent à `vendu`, avec `mode_vente = 'en_ligne'`, `prix_vente_cents` et `date_vente`.
3. Si la session de paiement expire (webhook `checkout.session.expired`), la commande passe à `annulee` et les objets redeviennent `disponible`.

### 4.4 `ligne_commande`

Un objet acheté dans une commande.

| Champ            | Type         | Contraintes                                       | Description                                                                                                                 |
| ---------------- | ------------ | ------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| `id`             | BIGINT       | PK                                                |                                                                                                                             |
| `commande_id`    | BIGINT       | FK → `commande.id`, NOT NULL, `ON DELETE CASCADE` |                                                                                                                             |
| `objet_id`       | BIGINT       | FK → `objet.id`, NOT NULL                         | Objet acheté. Le vendeur se retrouve par `objet → vente_garage → vendeur_id`.                                               |
| `titre_objet`    | VARCHAR(150) | NOT NULL                                          | Copie du titre au moment de l'achat.                                                                                        |
| `prix_cents`     | INTEGER      | NOT NULL, `CHECK (>= 0)`                          | Copie du prix au moment de l'achat.                                                                                         |
| `statut_retrait` | VARCHAR(20)  | NOT NULL, défaut `a_recuperer`                    | `a_recuperer`, `recupere`. L'acheteur récupère l'objet sur place pendant la vente de garage. Le vendeur confirme la remise. |

Contrainte : `UQ (commande_id, objet_id)`.

### 4.5 Historique des achats et des ventes

L'historique n'a pas besoin de tables supplémentaires. Les données sont déjà conservées, puisque rien n'est supprimé : les commandes restent, les objets passent à `vendu` ou `retire`, et les lignes de commande gardent une copie du titre et du prix. Deux **vues SQL** regroupent ces données pour l'affichage.

**Historique des achats** (page « Mes achats ») : les objets que l'acheteur a payés en ligne.

```sql
CREATE VIEW v_historique_achats AS
SELECT c.acheteur_id,
       c.id            AS commande_id,
       c.statut        AS statut_commande,
       c.date_paiement,
       lc.objet_id,
       lc.titre_objet,
       lc.prix_cents,
       lc.statut_retrait,
       vg.vendeur_id,
       vg.adresse      AS adresse_retrait,
       e.titre         AS evenement
FROM commande c
JOIN ligne_commande lc ON lc.commande_id = c.id
JOIN objet o           ON o.id = lc.objet_id
JOIN vente_garage vg   ON vg.id = o.vente_garage_id
JOIN evenement e       ON e.id = vg.evenement_id
WHERE c.statut IN ('payee', 'partiellement_remboursee', 'remboursee');
```

Les commandes `annulee` (jamais payées) sont exclues. Les commandes remboursées restent visibles avec leur statut, pour que l'acheteur voie le remboursement.

**Historique des ventes** (page « Mes ventes ») : tous les objets vendus par le vendeur, en ligne comme sur place, toutes ventes de garage confondues.

```sql
CREATE VIEW v_historique_ventes AS
SELECT vg.vendeur_id,
       vg.id           AS vente_garage_id,
       e.titre         AS evenement,
       o.id            AS objet_id,
       o.titre,
       o.mode_vente,
       o.prix_vente_cents,
       o.date_vente,
       c.id            AS commande_id,   -- NULL si vendu sur place
       c.acheteur_id,                    -- NULL si vendu sur place
       lc.statut_retrait
FROM objet o
JOIN vente_garage vg ON vg.id = o.vente_garage_id
JOIN evenement e     ON e.id = vg.evenement_id
LEFT JOIN ligne_commande lc
       ON lc.objet_id = o.id
      AND o.mode_vente = 'en_ligne'
      AND EXISTS (SELECT 1 FROM commande c2
                  WHERE c2.id = lc.commande_id AND c2.statut = 'payee')
LEFT JOIN commande c ON c.id = lc.commande_id
WHERE o.statut = 'vendu';
```

Le `LEFT JOIN` ne retient que la commande payée. Un objet a pu figurer dans une commande annulée avant d'être vendu à quelqu'un d'autre.

Ce que chaque vue permet d'afficher :

| Côté     | Question                                   | Source                                                                                                 |
| -------- | ------------------------------------------ | ------------------------------------------------------------------------------------------------------ |
| Acheteur | Qu'ai-je acheté, quand et à quel prix?     | `v_historique_achats`                                                                                  |
| Acheteur | Que me reste-t-il à récupérer?             | `v_historique_achats` filtrée sur `statut_retrait = 'a_recuperer'`                                     |
| Acheteur | Combien m'a-t-on remboursé?                | `remboursement` joint à `paiement.commande_id`                                                         |
| Vendeur  | Qu'ai-je vendu, à qui et à quel prix?      | `v_historique_ventes`                                                                                  |
| Vendeur  | Combien ai-je gagné par vente de garage?   | `v_historique_ventes`, `SUM(prix_vente_cents)` regroupé par `vente_garage_id`                          |
| Vendeur  | Combien Stripe m'a-t-il réellement versé?  | `transfert_vendeur` filtré sur `vendeur_id` et `statut = 'effectue'` (montants nets, après commission) |
| Vendeur  | Combien ai-je payé en frais d'inscription? | `paiement` de type `inscription` avec `payeur_id` = le vendeur et `statut = 'reussi'`                  |

Ce sont des vues ordinaires, recalculées à chaque lecture. Les données restent donc toujours à jour, sans duplication à synchroniser.

---

## 5. Paiements Stripe

Principe général : **aucune donnée de carte bancaire n'est stockée** par la plateforme. Le paiement se fait sur la page Stripe Checkout et la base de données ne garde que les identifiants Stripe, les montants et les statuts. La source de vérité sur l'état d'un paiement est Stripe : la base est mise à jour à la réception des webhooks.

### 5.1 `compte_stripe_vendeur`

Le compte Stripe Connect (type Express) d'un vendeur, sur lequel la plateforme lui transfère l'argent de ses ventes. Le vendeur le crée en remplissant le formulaire d'accueil de Stripe, qui vérifie son identité et ses coordonnées bancaires.

| Champ                    | Type         | Contraintes               | Description                                                                              |
| ------------------------ | ------------ | ------------------------- | ---------------------------------------------------------------------------------------- |
| `utilisateur_id`         | BIGINT       | PK, FK → `utilisateur.id` | Un vendeur a au plus un compte Connect (relation 1 à 0..1).                              |
| `stripe_account_id`      | VARCHAR(255) | UQ, NOT NULL              | Identifiant du compte Connect (`acct_...`).                                              |
| `paiements_actives`      | BOOLEAN      | NOT NULL, défaut `false`  | Copie de `charges_enabled` chez Stripe.                                                  |
| `versements_actives`     | BOOLEAN      | NOT NULL, défaut `false`  | Copie de `payouts_enabled` : le vendeur peut recevoir l'argent dans son compte bancaire. |
| `informations_completes` | BOOLEAN      | NOT NULL, défaut `false`  | Copie de `details_submitted` : le formulaire d'accueil Stripe est rempli.                |
| `date_creation`          | TIMESTAMPTZ  | NOT NULL, défaut `now()`  |                                                                                          |
| `date_maj`               | TIMESTAMPTZ  | NOT NULL, défaut `now()`  | Mis à jour par le webhook `account.updated`.                                             |

Règle : les objets d'un vendeur ne peuvent être achetés en ligne que si `paiements_actives` est vrai. Sinon, ils restent visibles mais l'achat se fait sur place.

On a mis ces champs dans une table séparée plutôt que dans `utilisateur` parce que la majorité des utilisateurs (les acheteurs) n'auront jamais de compte Connect.

### 5.2 `paiement`

Une transaction Stripe. La même table sert pour les trois types de paiements.

| Champ                        | Type         | Contraintes                          | Description                                                                                                                                                                                                               |
| ---------------------------- | ------------ | ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `id`                         | BIGINT       | PK                                   |                                                                                                                                                                                                                           |
| `type`                       | VARCHAR(20)  | NOT NULL                             | `inscription`, `commande` ou `forfait_marchand`.                                                                                                                                                                          |
| `vente_garage_id`            | BIGINT       | FK → `vente_garage.id`, NULL         | Rempli si `type = 'inscription'`.                                                                                                                                                                                         |
| `commande_id`                | BIGINT       | FK → `commande.id`, NULL             | Rempli si `type = 'commande'`.                                                                                                                                                                                            |
| `inscription_marchand_id`    | BIGINT       | FK → `inscription_marchand.id`, NULL | Rempli si `type = 'forfait_marchand'`.                                                                                                                                                                                    |
| `payeur_id`                  | BIGINT       | FK → `utilisateur.id`, NOT NULL      | Le vendeur (inscription), l'acheteur (commande) ou le propriétaire du commerce (forfait marchand).                                                                                                                        |
| `stripe_checkout_session_id` | VARCHAR(255) | UQ, NOT NULL                         | Session Stripe Checkout (`cs_...`), créée quand l'utilisateur clique « Payer ». Permet de faire le lien avec le webhook reçu.                                                                                             |
| `stripe_payment_intent_id`   | VARCHAR(255) | UQ, NULL                             | Intention de paiement (`pi_...`). Stripe la fournit une fois le paiement amorcé. Sert pour les remboursements.                                                                                                            |
| `stripe_charge_id`           | VARCHAR(255) | NULL                                 | Prélèvement réussi (`ch_...`). Sert de `source_transaction` pour les transferts aux vendeurs.                                                                                                                             |
| `montant_avant_taxes_cents`  | INTEGER      | NOT NULL, `CHECK (>= 0)`             | Prix de l'inscription, du forfait ou de la commande, avant taxes.                                                                                                                                                         |
| `tps_cents`                  | INTEGER      | NOT NULL, défaut `0`                 | TPS facturée (voir 5.6).                                                                                                                                                                                                  |
| `tvq_cents`                  | INTEGER      | NOT NULL, défaut `0`                 | TVQ facturée.                                                                                                                                                                                                             |
| `montant_cents`              | INTEGER      | NOT NULL, `CHECK (> 0)`              | Montant total facturé, taxes comprises. `CHECK (montant_cents = montant_avant_taxes_cents + tps_cents + tvq_cents)`. Copié au moment du paiement, puisque le prix de l'événement ou de l'objet peut changer par la suite. |
| `frais_stripe_cents`         | INTEGER      | NULL                                 | Frais retenus par Stripe, connus après le paiement. Utile pour la comptabilité.                                                                                                                                           |
| `devise`                     | CHAR(3)      | NOT NULL, défaut `CAD`               | Code ISO 4217.                                                                                                                                                                                                            |
| `statut`                     | VARCHAR(30)  | NOT NULL                             | `en_attente`, `reussi`, `echoue`, `expire`, `rembourse`, `partiellement_rembourse`.                                                                                                                                       |
| `code_erreur`                | VARCHAR(100) | NULL                                 | Code d'erreur Stripe en cas d'échec (ex. `card_declined`). Permet d'afficher un message clair.                                                                                                                            |
| `date_creation`              | TIMESTAMPTZ  | NOT NULL, défaut `now()`             |                                                                                                                                                                                                                           |
| `date_maj`                   | TIMESTAMPTZ  | NOT NULL, défaut `now()`             |                                                                                                                                                                                                                           |

Contraintes et règles :

- Un paiement porte sur exactement une chose, et la clé étrangère remplie correspond au type :

  ```sql
  CHECK (
    num_nonnulls(vente_garage_id, commande_id, inscription_marchand_id) = 1
    AND (type <> 'inscription'      OR vente_garage_id IS NOT NULL)
    AND (type <> 'commande'         OR commande_id IS NOT NULL)
    AND (type <> 'forfait_marchand' OR inscription_marchand_id IS NOT NULL)
  )
  ```

- La relation est 1 à plusieurs (et non 1 à 1) : un premier essai peut échouer ou expirer avant qu'un deuxième réussisse, et on garde l'historique de tous les essais.

### 5.3 `transfert_vendeur`

La part d'une commande reversée à un vendeur. Une commande qui contient des objets de trois vendeurs donne trois transferts.

| Champ                | Type         | Contraintes                     | Description                                                                                        |
| -------------------- | ------------ | ------------------------------- | -------------------------------------------------------------------------------------------------- |
| `id`                 | BIGINT       | PK                              |                                                                                                    |
| `paiement_id`        | BIGINT       | FK → `paiement.id`, NOT NULL    | Paiement d'où vient l'argent.                                                                      |
| `commande_id`        | BIGINT       | FK → `commande.id`, NOT NULL    | Copié depuis le paiement pour simplifier les requêtes par commande.                                |
| `vendeur_id`         | BIGINT       | FK → `utilisateur.id`, NOT NULL | Vendeur qui reçoit l'argent. Son `compte_stripe_vendeur` indique le compte de destination.         |
| `stripe_transfer_id` | VARCHAR(255) | UQ, NULL                        | Identifiant du transfert (`tr_...`). `NULL` tant que le transfert n'a pas été créé chez Stripe.    |
| `montant_brut_cents` | INTEGER      | NOT NULL                        | Somme des lignes de la commande appartenant à ce vendeur.                                          |
| `commission_cents`   | INTEGER      | NOT NULL, défaut `0`            | Part conservée par la plateforme.                                                                  |
| `montant_net_cents`  | INTEGER      | NOT NULL                        | `CHECK (montant_net_cents = montant_brut_cents - commission_cents)`. Montant réellement transféré. |
| `statut`             | VARCHAR(20)  | NOT NULL                        | `en_attente`, `effectue`, `annule` (transfert renversé à la suite d'un remboursement).             |
| `date_creation`      | TIMESTAMPTZ  | NOT NULL, défaut `now()`        |                                                                                                    |

Contrainte : `UQ (commande_id, vendeur_id)`, soit un transfert par vendeur et par commande.

### 5.4 `remboursement`

Un remboursement, total ou partiel, d'un paiement. Par exemple, un objet acheté mais jamais remis.

| Champ              | Type         | Contraintes                  | Description                                                                                                                             |
| ------------------ | ------------ | ---------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `id`               | BIGINT       | PK                           |                                                                                                                                         |
| `paiement_id`      | BIGINT       | FK → `paiement.id`, NOT NULL |                                                                                                                                         |
| `stripe_refund_id` | VARCHAR(255) | UQ, NOT NULL                 | Identifiant du remboursement (`re_...`).                                                                                                |
| `montant_cents`    | INTEGER      | NOT NULL, `CHECK (> 0)`      | La somme des remboursements d'un paiement ne doit pas dépasser `paiement.montant_cents` (règle applicative, aussi vérifiée par Stripe). |
| `raison`           | VARCHAR(30)  | NULL                         | `demande_client`, `doublon`, `fraude`, `objet_non_remis`.                                                                               |
| `statut`           | VARCHAR(20)  | NOT NULL                     | `en_attente`, `reussi`, `echoue`.                                                                                                       |
| `date_creation`    | TIMESTAMPTZ  | NOT NULL, défaut `now()`     |                                                                                                                                         |

### 5.5 `evenement_stripe`

Journal des webhooks reçus de Stripe. Stripe peut envoyer le même événement plusieurs fois, ou dans le désordre. Ce journal permet de traiter chaque événement **une seule fois** (idempotence) et de rejouer ceux qui ont échoué.

| Champ             | Type         | Contraintes              | Description                                                                                                                            |
| ----------------- | ------------ | ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------- |
| `id`              | BIGINT       | PK                       |                                                                                                                                        |
| `stripe_event_id` | VARCHAR(255) | UQ, NOT NULL             | Identifiant de l'événement (`evt_...`). Si l'insertion échoue à cause de cette contrainte, l'événement a déjà été reçu et on l'ignore. |
| `type`            | VARCHAR(100) | NOT NULL                 | Ex. `checkout.session.completed`, `checkout.session.expired`, `charge.refunded`, `account.updated`.                                    |
| `donnees`         | JSONB        | NOT NULL                 | Contenu complet reçu, pour le débogage et l'audit.                                                                                     |
| `statut`          | VARCHAR(20)  | NOT NULL, défaut `recu`  | `recu`, `traite`, `en_erreur`.                                                                                                         |
| `erreur`          | TEXT         | NULL                     | Message d'erreur si le traitement a échoué.                                                                                            |
| `date_reception`  | TIMESTAMPTZ  | NOT NULL, défaut `now()` |                                                                                                                                        |
| `date_traitement` | TIMESTAMPTZ  | NULL                     |                                                                                                                                        |

La signature de chaque webhook est vérifiée avec la clé secrète de webhook avant l'insertion. Les clés Stripe (clé secrète d'API, clé de webhook) ne sont **pas** dans la base de données : elles sont dans les variables d'environnement du serveur.

### 5.6 `taux_taxe`

Les taux de TPS et de TVQ en vigueur, avec leur période de validité. Les taux sont des données et non des constantes dans le code : quand un taux change, on ajoute une ligne, et les anciens paiements gardent le montant calculé à l'époque.

| Champ        | Type         | Contraintes                   | Description                                           |
| ------------ | ------------ | ----------------------------- | ----------------------------------------------------- |
| `id`         | BIGINT       | PK                            |                                                       |
| `code`       | VARCHAR(10)  | NOT NULL                      | `TPS` ou `TVQ`.                                       |
| `taux`       | NUMERIC(6,5) | NOT NULL, `CHECK (taux >= 0)` | Ex. `0.05000` pour la TPS, `0.09975` pour la TVQ.     |
| `date_debut` | DATE         | NOT NULL                      | Premier jour d'application.                           |
| `date_fin`   | DATE         | NULL                          | Dernier jour d'application. `NULL` = taux en vigueur. |

Contrainte : `UQ (code, date_debut)`.

Ce qui est taxé : seulement les services que la plateforme vend elle-même, soit l'inscription d'une vente de garage, le forfait marchand et les frais de service d'une commande. Le prix des objets n'est pas taxé par la plateforme, puisqu'il s'agit d'une vente entre particuliers.

Calcul : chaque taxe est calculée sur le montant avant taxes, puis arrondie au cent le plus proche. Le résultat est copié dans `paiement.tps_cents` et `paiement.tvq_cents` (et dans `commande` pour les frais de service). Les prix affichés dans `evenement.prix_inscription_cents` et `forfait_marchand.prix_cents` sont donc **avant taxes**.

Les numéros d'inscription de la plateforme aux fichiers de la TPS et de la TVQ figurent sur les reçus. Ce sont des paramètres de configuration, pas des données de la base. Les règles fiscales (seuil de petit fournisseur, règles propres aux plateformes de vente en ligne) sont à valider avec un comptable avant la mise en production.

---

## 6. Échanges et carte

### 6.1 `conversation`

Fil de discussion entre un acheteur et le vendeur au sujet d'un objet, par exemple pour poser une question sur son état ou négocier un prix.

| Champ           | Type        | Contraintes                     | Description                             |
| --------------- | ----------- | ------------------------------- | --------------------------------------- |
| `id`            | BIGINT      | PK                              |                                         |
| `objet_id`      | BIGINT      | FK → `objet.id`, NOT NULL       | Objet dont il est question.             |
| `acheteur_id`   | BIGINT      | FK → `utilisateur.id`, NOT NULL | Utilisateur qui a amorcé la discussion. |
| `date_creation` | TIMESTAMPTZ | NOT NULL, défaut `now()`        |                                         |

Contraintes et règles :

- `UQ (objet_id, acheteur_id)` : un seul fil par acheteur et par objet.
- Le vendeur n'est pas stocké : on le retrouve par `objet → vente_garage → vendeur_id`. On évite ainsi d'avoir deux sources de vérité.
- Règle applicative : l'acheteur ne peut pas être le vendeur de l'objet.

### 6.2 `message`

Un message dans une conversation.

| Champ             | Type        | Contraintes                                           | Description                                                                       |
| ----------------- | ----------- | ----------------------------------------------------- | --------------------------------------------------------------------------------- |
| `id`              | BIGINT      | PK                                                    |                                                                                   |
| `conversation_id` | BIGINT      | FK → `conversation.id`, NOT NULL, `ON DELETE CASCADE` |                                                                                   |
| `expediteur_id`   | BIGINT      | FK → `utilisateur.id`, NOT NULL                       | Doit être l'acheteur ou le vendeur de la conversation (règle applicative).        |
| `contenu`         | TEXT        | NOT NULL                                              |                                                                                   |
| `date_envoi`      | TIMESTAMPTZ | NOT NULL, défaut `now()`                              |                                                                                   |
| `date_lecture`    | TIMESTAMPTZ | NULL                                                  | `NULL` = pas encore lu par le destinataire. Sert à afficher les messages non lus. |

Index sur `(conversation_id, date_envoi)` pour afficher rapidement un fil en ordre chronologique.

### 6.3 `marchand`

La fiche d'un commerce de la région (restaurant, café, boutique, etc.) qui veut s'afficher sur la carte des acheteurs. Le propriétaire crée d'abord un compte `utilisateur` ordinaire, puis il crée la fiche de son commerce.

| Champ             | Type         | Contraintes                              | Description                                                                                                                                                                                     |
| ----------------- | ------------ | ---------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `id`              | BIGINT       | PK                                       |                                                                                                                                                                                                 |
| `proprietaire_id` | BIGINT       | FK → `utilisateur.id`, NOT NULL          | Utilisateur qui gère la fiche et paie les forfaits. Une personne peut gérer plusieurs commerces.                                                                                                |
| `ville_id`        | BIGINT       | FK → `ville.id`, NOT NULL                |                                                                                                                                                                                                 |
| `nom`             | VARCHAR(150) | NOT NULL                                 |                                                                                                                                                                                                 |
| `type`            | VARCHAR(20)  | NOT NULL                                 | `restaurant`, `cafe`, `boutique`, `autre`. Sert de filtre sur la carte.                                                                                                                         |
| `description`     | TEXT         | NULL                                     | Présentation affichée dans la fiche.                                                                                                                                                            |
| `neq`             | VARCHAR(10)  | UQ, NULL                                 | Numéro d'entreprise du Québec. Permet à la personne qui valide la fiche de vérifier que l'entreprise existe au registre.                                                                        |
| `adresse`         | VARCHAR(255) | NOT NULL                                 |                                                                                                                                                                                                 |
| `latitude`        | NUMERIC(9,6) | NOT NULL                                 | Position sur la carte.                                                                                                                                                                          |
| `longitude`       | NUMERIC(9,6) | NOT NULL                                 |                                                                                                                                                                                                 |
| `telephone`       | VARCHAR(20)  | NULL                                     |                                                                                                                                                                                                 |
| `courriel`        | VARCHAR(255) | NULL                                     | Courriel public du commerce, distinct du courriel de connexion du propriétaire.                                                                                                                 |
| `site_web`        | VARCHAR(255) | NULL                                     |                                                                                                                                                                                                 |
| `logo_url`        | VARCHAR(500) | NULL                                     | Emplacement du logo dans le stockage d'images.                                                                                                                                                  |
| `statut`          | VARCHAR(20)  | NOT NULL, défaut `en_attente_validation` | `en_attente_validation`, `actif`, `refuse`, `suspendu`. Un utilisateur qui a la permission `valider_marchands` pour cette ville valide la fiche avant qu'elle puisse s'inscrire à un événement. |
| `date_creation`   | TIMESTAMPTZ  | NOT NULL, défaut `now()`                 |                                                                                                                                                                                                 |

### 6.4 `forfait_marchand`

La grille de prix offerte aux marchands. Elle est gérée par les utilisateurs qui ont la permission `gerer_forfaits` et n'est pas inscrite dans le code : on peut changer un prix ou ajouter un forfait sans redéployer l'application.

| Champ           | Type        | Contraintes              | Description                                                                                                   |
| --------------- | ----------- | ------------------------ | ------------------------------------------------------------------------------------------------------------- |
| `id`            | BIGINT      | PK                       |                                                                                                               |
| `nom`           | VARCHAR(50) | UQ, NOT NULL             | Ex. « Essentiel », « Vedette ».                                                                               |
| `description`   | TEXT        | NULL                     | Ce que le forfait comprend, affiché sur la page des prix.                                                     |
| `prix_cents`    | INTEGER     | NOT NULL, `CHECK (>= 0)` | Prix pour un événement. Un forfait à 0 $ est possible (ex. lancement de la plateforme).                       |
| `mise_en_avant` | BOOLEAN     | NOT NULL, défaut `false` | Le marchand s'affiche en premier, avec une épingle distincte sur la carte.                                    |
| `nb_offres_max` | SMALLINT    | NOT NULL, défaut `1`     | Nombre de promotions que le marchand peut publier pendant l'événement.                                        |
| `actif`         | BOOLEAN     | NOT NULL, défaut `true`  | Un forfait retiré passe à `false` au lieu d'être supprimé, puisque d'anciennes inscriptions y font référence. |

Exemple de contenu :

| `nom`     | `prix_cents` | `mise_en_avant` | `nb_offres_max` |
| --------- | ------------ | --------------- | --------------- |
| Essentiel | 2500 (25 $)  | `false`         | 1               |
| Vedette   | 7500 (75 $)  | `true`          | 3               |

Ces prix servent seulement d'exemple : ce sont des données, pas des valeurs inscrites dans le schéma.

### 6.5 `inscription_marchand`

L'inscription d'un marchand à un événement, avec le forfait choisi. C'est l'équivalent, pour un marchand, de la `vente_garage` d'un vendeur. Elle remplace l'ancienne table d'association `marchand_evenement`, parce qu'elle porte maintenant un prix, un statut et des paiements : elle a besoin de son propre `id`.

| Champ           | Type         | Contraintes                          | Description                                                                                                                        |
| --------------- | ------------ | ------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| `id`            | BIGINT       | PK                                   |                                                                                                                                    |
| `marchand_id`   | BIGINT       | FK → `marchand.id`, NOT NULL         |                                                                                                                                    |
| `evenement_id`  | BIGINT       | FK → `evenement.id`, NOT NULL        |                                                                                                                                    |
| `forfait_id`    | BIGINT       | FK → `forfait_marchand.id`, NOT NULL | Forfait choisi.                                                                                                                    |
| `prix_cents`    | INTEGER      | NOT NULL, `CHECK (>= 0)`             | Copie du prix du forfait au moment de l'inscription. Le prix du forfait peut changer par la suite sans modifier ce qui a été payé. |
| `offre`         | VARCHAR(255) | NULL                                 | Promotion offerte aux visiteurs pendant l'événement (ex. « Café gratuit avec un déjeuner »).                                       |
| `statut`        | VARCHAR(20)  | NOT NULL                             | `en_attente_paiement`, `active`, `annulee`.                                                                                        |
| `date_creation` | TIMESTAMPTZ  | NOT NULL, défaut `now()`             |                                                                                                                                    |

Contraintes et règles :

- `UQ (marchand_id, evenement_id)` : un marchand ne s'inscrit qu'une fois au même événement.
- Seul un marchand `actif` peut s'inscrire, et seulement à un forfait `actif`.
- L'inscription passe à `active` quand un `paiement` de type `forfait_marchand` est `reussi`, ou dès sa création si le prix est de 0 $. Seules les inscriptions `active` s'affichent sur la carte de l'événement.

---

## 7. Engagement et confiance

### 7.1 `favori_objet` et `favori_vente_garage`

L'acheteur met de côté un objet ou une vente de garage pour la retrouver plus tard, par exemple pour préparer son itinéraire du samedi. Ce sont deux tables d'association, sur le même modèle que `objet_mot_cle` : la clé primaire composée empêche d'ajouter deux fois le même favori.

`favori_objet` :

| Champ            | Type        | Contraintes                                    | Description |
| ---------------- | ----------- | ---------------------------------------------- | ----------- |
| `utilisateur_id` | BIGINT      | PK, FK → `utilisateur.id`, `ON DELETE CASCADE` |             |
| `objet_id`       | BIGINT      | PK, FK → `objet.id`, `ON DELETE CASCADE`       |             |
| `date_ajout`     | TIMESTAMPTZ | NOT NULL, défaut `now()`                       |             |

`favori_vente_garage` :

| Champ             | Type        | Contraintes                                     | Description |
| ----------------- | ----------- | ----------------------------------------------- | ----------- |
| `utilisateur_id`  | BIGINT      | PK, FK → `utilisateur.id`, `ON DELETE CASCADE`  |             |
| `vente_garage_id` | BIGINT      | PK, FK → `vente_garage.id`, `ON DELETE CASCADE` |             |
| `date_ajout`      | TIMESTAMPTZ | NOT NULL, défaut `now()`                        |             |

On a choisi deux tables plutôt qu'une seule table `favori` avec deux colonnes facultatives. Chaque table garde ainsi une clé primaire composée simple et des clés étrangères toujours remplies.

Quand un objet mis en favori est vendu ou retiré, il reste dans la liste mais s'affiche comme non disponible.

### 7.2 `alerte_recherche`

Une recherche enregistrée par l'acheteur. Quand un nouvel objet correspond, l'acheteur est averti. C'est la réponse au besoin du parent pressé de la vision client : il n'a pas le temps de parcourir toutes les ventes, alors la plateforme le prévient.

| Champ                | Type         | Contraintes                                          | Description                                                                         |
| -------------------- | ------------ | ---------------------------------------------------- | ----------------------------------------------------------------------------------- |
| `id`                 | BIGINT       | PK                                                   |                                                                                     |
| `utilisateur_id`     | BIGINT       | FK → `utilisateur.id`, NOT NULL, `ON DELETE CASCADE` |                                                                                     |
| `mots_cles`          | VARCHAR(255) | NOT NULL                                             | Texte recherché, ex. « vélo enfant ». Comparé aux mots-clés et au titre des objets. |
| `categorie_id`       | BIGINT       | FK → `categorie.id`, NULL                            | Limite l'alerte à une catégorie (et à ses sous-catégories).                         |
| `latitude`           | NUMERIC(9,6) | NULL                                                 | Centre de la zone recherchée, souvent le domicile de l'acheteur.                    |
| `longitude`          | NUMERIC(9,6) | NULL                                                 |                                                                                     |
| `rayon_km`           | NUMERIC(5,2) | NULL, `CHECK (rayon_km > 0)`                         | Distance maximale autour du centre.                                                 |
| `prix_max_cents`     | INTEGER      | NULL, `CHECK (>= 0)`                                 | Prix maximum. `NULL` = pas de limite.                                               |
| `active`             | BOOLEAN      | NOT NULL, défaut `true`                              | L'acheteur peut suspendre une alerte sans la supprimer.                             |
| `date_dernier_envoi` | TIMESTAMPTZ  | NULL                                                 | Dernier avis envoyé. Évite d'envoyer plusieurs fois le même objet.                  |
| `date_creation`      | TIMESTAMPTZ  | NOT NULL, défaut `now()`                             |                                                                                     |

Contraintes et règles :

- `CHECK ((latitude IS NULL AND longitude IS NULL AND rayon_km IS NULL) OR (latitude IS NOT NULL AND longitude IS NOT NULL AND rayon_km IS NOT NULL))` : la zone est soit complète, soit absente.
- Un acheteur peut avoir au plus 10 alertes actives (règle applicative).
- Quand un objet est publié, l'application compare l'objet aux alertes actives et crée une `notification` pour chaque alerte qui correspond. Seuls les objets publiés après `date_dernier_envoi` sont pris en compte.

### 7.3 `notification`

Les avis envoyés à un utilisateur, affichés dans l'application (la cloche avec le compteur) et, au besoin, aussi envoyés par courriel.

| Champ                 | Type         | Contraintes                                          | Description                                                                                                                                                  |
| --------------------- | ------------ | ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `id`                  | BIGINT       | PK                                                   |                                                                                                                                                              |
| `utilisateur_id`      | BIGINT       | FK → `utilisateur.id`, NOT NULL, `ON DELETE CASCADE` | Destinataire.                                                                                                                                                |
| `type`                | VARCHAR(30)  | NOT NULL                                             | `nouveau_message`, `alerte_trouvee`, `objet_vendu`, `commande_payee`, `transfert_effectue`, `evaluation_recue`, `signalement_traite`, `inscription_activee`. |
| `titre`               | VARCHAR(150) | NOT NULL                                             | Ex. « Nouveau vélo trouvé près de chez vous ».                                                                                                               |
| `contenu`             | TEXT         | NULL                                                 |                                                                                                                                                              |
| `lien`                | VARCHAR(500) | NULL                                                 | Adresse de la page à ouvrir dans l'application, ex. `/objets/1234`.                                                                                          |
| `date_lecture`        | TIMESTAMPTZ  | NULL                                                 | `NULL` = non lue.                                                                                                                                            |
| `date_envoi_courriel` | TIMESTAMPTZ  | NULL                                                 | `NULL` = pas envoyée par courriel.                                                                                                                           |
| `date_creation`       | TIMESTAMPTZ  | NOT NULL, défaut `now()`                             |                                                                                                                                                              |

Index sur `(utilisateur_id, date_lecture)` pour compter rapidement les notifications non lues.

La notification garde un simple `lien` plutôt qu'une clé étrangère vers chaque table possible (message, objet, commande, etc.). Une notification n'est qu'un avis : si l'élément visé disparaît, le lien mène à une page « introuvable », ce qui est acceptable. On évite ainsi une table avec huit colonnes facultatives. Les notifications de plus de 6 mois peuvent être supprimées par une tâche de nettoyage.

### 7.4 `evaluation`

L'acheteur note le vendeur après avoir récupéré ses objets. Les notes bâtissent la confiance entre inconnus.

| Champ             | Type        | Contraintes                              | Description                                                                                                         |
| ----------------- | ----------- | ---------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| `id`              | BIGINT      | PK                                       |                                                                                                                     |
| `commande_id`     | BIGINT      | FK → `commande.id`, NOT NULL             | Commande qui prouve l'achat.                                                                                        |
| `auteur_id`       | BIGINT      | FK → `utilisateur.id`, NOT NULL          | L'acheteur. Doit être `commande.acheteur_id` (règle applicative).                                                   |
| `vendeur_id`      | BIGINT      | FK → `utilisateur.id`, NOT NULL          | Le vendeur évalué.                                                                                                  |
| `note`            | SMALLINT    | NOT NULL, `CHECK (note BETWEEN 1 AND 5)` | Nombre d'étoiles.                                                                                                   |
| `commentaire`     | TEXT        | NULL                                     |                                                                                                                     |
| `reponse_vendeur` | TEXT        | NULL                                     | Le vendeur peut répondre une fois, publiquement.                                                                    |
| `statut`          | VARCHAR(20) | NOT NULL, défaut `publiee`               | `publiee` ou `masquee` (par un utilisateur qui a la permission `masquer_evaluations`, à la suite d'un signalement). |
| `date_creation`   | TIMESTAMPTZ | NOT NULL, défaut `now()`                 |                                                                                                                     |

Contraintes et règles :

- `UQ (commande_id, vendeur_id)` : une seule évaluation par vendeur et par commande, même si la commande contient plusieurs objets du même vendeur. Un vendeur ne peut donc pas accumuler les étoiles avec une seule commande.
- On ne peut évaluer que si la commande est `payee` et qu'au moins une ligne de ce vendeur est `recupere`. C'est ce qui garantit que seuls les vrais acheteurs donnent des notes.
- Les ventes conclues sur place ne peuvent pas être évaluées, puisqu'aucune commande ne prouve l'achat.
- La note moyenne d'un vendeur n'est pas stockée : elle se calcule avec `AVG(note)` sur ses évaluations `publiee`.

### 7.5 `signalement`

Un utilisateur signale un contenu problématique aux modérateurs (les utilisateurs qui ont la permission `traiter_signalements`) : une annonce frauduleuse, une fausse adresse, un objet interdit, un message abusif. C'est un outil de plus contre l'usurpation d'identité ou d'adresse dont parle la vision client.

| Champ                  | Type        | Contraintes                     | Description                                                                                                     |
| ---------------------- | ----------- | ------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| `id`                   | BIGINT      | PK                              |                                                                                                                 |
| `auteur_id`            | BIGINT      | FK → `utilisateur.id`, NOT NULL | Utilisateur qui fait le signalement.                                                                            |
| `type_cible`           | VARCHAR(20) | NOT NULL                        | `objet`, `vente_garage`, `marchand`, `message`, `evaluation` ou `utilisateur`.                                  |
| `objet_id`             | BIGINT      | FK → `objet.id`, NULL           | Rempli si `type_cible = 'objet'`.                                                                               |
| `vente_garage_id`      | BIGINT      | FK → `vente_garage.id`, NULL    | Rempli si `type_cible = 'vente_garage'`.                                                                        |
| `marchand_id`          | BIGINT      | FK → `marchand.id`, NULL        | Rempli si `type_cible = 'marchand'`.                                                                            |
| `message_id`           | BIGINT      | FK → `message.id`, NULL         | Rempli si `type_cible = 'message'`.                                                                             |
| `evaluation_id`        | BIGINT      | FK → `evaluation.id`, NULL      | Rempli si `type_cible = 'evaluation'`.                                                                          |
| `utilisateur_cible_id` | BIGINT      | FK → `utilisateur.id`, NULL     | Rempli si `type_cible = 'utilisateur'`.                                                                         |
| `motif`                | VARCHAR(30) | NOT NULL                        | `fraude`, `fausse_adresse`, `objet_interdit`, `contenu_inapproprie`, `harcelement`, `autre`.                    |
| `description`          | TEXT        | NULL                            | Explication donnée par l'auteur.                                                                                |
| `statut`               | VARCHAR(20) | NOT NULL, défaut `ouvert`       | `ouvert`, `en_traitement`, `resolu`, `rejete`.                                                                  |
| `traite_par_id`        | BIGINT      | FK → `utilisateur.id`, NULL     | Modérateur qui a traité le signalement. Il doit avoir la permission `traiter_signalements` (règle applicative). |
| `decision`             | TEXT        | NULL                            | Mesure prise : contenu masqué, compte suspendu, aucune mesure, etc.                                             |
| `date_creation`        | TIMESTAMPTZ | NOT NULL, défaut `now()`        |                                                                                                                 |
| `date_traitement`      | TIMESTAMPTZ | NULL                            |                                                                                                                 |
