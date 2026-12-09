### User

Comptes des utilisateurs de la plateforme. Contient les informations d'identité, l'adresse courriel servant à la connexion, le mot de passe haché ainsi que la date du dernier changement de mot de passe.

|     | Champ               | Type         |
| --- | ------------------- | ------------ |
| PK  | `Id`                | BIGINT       |
|     | `FirstName`         | VARCHAR(96)  |
|     | `LastName`          | VARCHAR(96)  |
|     | `Email`             | VARCHAR(160) |
|     | `Password`          | VARCHAR(255) |
|     | `PasswordChangedOn` | TIMESTAMPTZ  |
|     | `DateCreation`      | TIMESTAMPTZ  |

### PasswordReset

Demandes de réinitialisation de mot de passe. Chaque demande génère un jeton unique lié à un utilisateur, valide jusqu'à sa date d'expiration et utilisable une seule fois (`UsedAt`).

|     | Champ       | Type        |
| --- | ----------- | ----------- |
| PK  | `Id`        | BIGINT      |
| FK  | `UserId`    | BIGINT      |
|     | `Token`     | CHAR(30)    |
|     | `CreatedAt` | TIMESTAMPTZ |
|     | `UsedAt`    | TIMESTAMPTZ |
|     | `ExpiresAt` | TIMESTAMPTZ |

### Permission

Liste des actions élémentaires autorisables dans l'application (ex. créer une vente de garage, modérer une participation). Le `Code` est utilisé par le code applicatif pour vérifier les droits.

|     | Champ   | Type        |
| --- | ------- | ----------- |
| PK  | `Id`    | BIGINT      |
|     | `Code`  | VARCHAR(64) |
|     | `Title` | TEXT        |

### Role

Rôles attribuables aux utilisateurs (ex. administrateur, responsable régional, participant). Un rôle regroupe un ensemble de permissions.

|     | Champ         | Type         |
| --- | ------------- | ------------ |
| PK  | `Id`          | BIGINT       |
|     | `Code`        | VARCHAR(64)  |
|     | `Title`       | VARCHAR(64)  |
|     | `Description` | VARCHAR(255) |

### RolePermission

Table d'association entre les rôles et les permissions (relation plusieurs-à-plusieurs). Définit quelles permissions sont accordées par chaque rôle.

| Champ  | Champ          | Type   |
| ------ | -------------- | ------ |
| PK, FK | `RoleId`       | BIGINT |
| PK, FK | `PermissionId` | BIGINT |

### UserRole

Attribution d'un rôle à un utilisateur, optionnellement limitée à une région. Conserve l'utilisateur ayant fait l'attribution (`AssignedBy`) et la date, à des fins de traçabilité.

|     | Champ          | Type        |
| --- | -------------- | ----------- |
| PK  | `Id`           | BIGINT      |
| FK  | `UserId`       | BIGINT      |
| FK  | `RoleId`       | BIGINT      |
| FK  | `RegionId`     | BIGINT      |
| FK  | `AssignedBy`   | BIGINT      |
|     | `DateAssigned` | TIMESTAMPTZ |

### Region

Régions géographiques dans lesquelles sont organisées les ventes de garage. Sert aussi à délimiter la portée des rôles régionaux.

|     | Champ  | Type        |
| --- | ------ | ----------- |
| PK  | `Id`   | BIGINT      |
|     | `Name` | VARCHAR(96) |

### RegionPostalCodePrefix

Préfixes de code postal (3 premiers caractères, RTA) couverts par chaque région. Permet de déterminer automatiquement la région d'une adresse à partir de son code postal.

|        | Champ      | Type    |
| ------ | ---------- | ------- |
| PK, FK | `RegionId` | BIGINT  |
| PK     | `Prefix`   | CHAR(3) |

### GarageSale

Événements de vente de garage organisés dans une région, sur une période donnée. Le statut indique l'état de l'événement (ex. brouillon, ouvert aux inscriptions, en cours, terminé).

|     | Champ                | Type        |
| --- | -------------------- | ----------- |
| PK  | `Id`                 | BIGINT      |
| FK  | `RegionId`           | BIGINT      |
|     | `Title`              | VARCHAR(96) |
| FK  | `GarageSaleStatusId` | BIGINT      |
|     | `DateStart`          | TIMESTAMPTZ |
|     | `DateEnd`            | TIMESTAMPTZ |

### GarageSaleStatus

Table de référence des statuts possibles d'un événement de vente de garage (ex. brouillon, ouvert aux inscriptions, en cours, terminé, annulé). Chaque `GarageSale` y est rattachée par `GarageSaleStatusId`. Les valeurs permises sont donc centralisées et peuvent être modifiées sans toucher au schéma.

|     | Champ  | Type        |
| --- | ------ | ----------- |
| PK  | `Id`   | BIGINT      |
|     | `Name` | VARCHAR(56) |

### Participation

Inscription d'un utilisateur à une vente de garage. Précise l'adresse où il tiendra sa vente, ses heures d'ouverture, une description et le statut de l'inscription (ex. en attente, approuvée, refusée).

|     | Champ                   | Type        |
| --- | ----------------------- | ----------- |
| PK  | `Id`                    | BIGINT      |
| FK  | `UserId`                | BIGINT      |
| FK  | `GarageSaleId`          | BIGINT      |
|     | `Address`               | VARCHAR(96) |
|     | `PostalCode`            | char(6)     |
|     | `HourOpening`           | TIME        |
|     | `HourClosing`           | TIME        |
|     | `Description`           | TEXT        |
| FK  | `ParticipationStatusId` | BIGINT      |

### ParticipationStatus

Table de référence des statuts possibles d'une inscription à une vente de garage (ex. en attente, approuvée, refusée, annulée). Chaque `Participation` y est rattachée par `ParticipationStatusId`. Les valeurs permises sont donc centralisées et peuvent être modifiées sans toucher au schéma.

|     | Champ  | Type        |
| --- | ------ | ----------- |
| PK  | `Id`   | BIGINT      |
|     | `Name` | VARCHAR(56) |

### Category

Catégories servant à classer les items mis en vente (ex. meubles, vêtements, électronique).

|     | Champ  | Type        |
| --- | ------ | ----------- |
| PK  | `Id`   | BIGINT      |
|     | `Name` | VARCHAR(96) |

### Item

Objets mis en vente par un utilisateur. Contient la description, le prix demandé, l'état de l'objet, son statut et son mode de vente. Lorsque l'objet est vendu, on y enregistre le prix final, la participation lors de laquelle il a été vendu et la date de vente.

|     | Champ                 | Type         |
| --- | --------------------- | ------------ |
| PK  | `Id`                  | BIGINT       |
| FK  | `UserId`              | BIGINT       |
| FK  | `CategoryId`          | BIGINT       |
|     | `Title`               | VARCHAR(150) |
|     | `Description`         | TEXT         |
|     | `Price`               | INTEGER      |
|     | `Condition`           | VARCHAR(20)  |
| FK  | `ItemStatusId`        | BIGINT       |
|     | `SaleMode`            | VARCHAR(20)  |
|     | `SalePrice`           | INTEGER      |
| FK  | `SoldParticipationId` | BIGINT       |
|     | `DateSold`            | TIMESTAMPTZ  |
|     | `DateCreation`        | TIMESTAMPTZ  |

### ItemParticipation

Table d'association entre les items et les participations (relation plusieurs-à-plusieurs). Indique dans quelles ventes de garage un item est offert, un même item pouvant être proposé à plusieurs ventes successives tant qu'il n'est pas vendu.

|        | Champ             | Type        |
| ------ | ----------------- | ----------- |
| PK, FK | `ItemId`          | BIGINT      |
| PK, FK | `ParticipationId` | BIGINT      |
|        | `DateAdded`       | TIMESTAMPTZ |

### ItemStatus

Table de référence des statuts possibles d'un item (ex. disponible, réservé, vendu, retiré). Chaque `Item` y est rattaché par `ItemStatusId`. Les valeurs permises sont donc centralisées et peuvent être modifiées sans toucher au schéma.

|     | Champ  | Type        |
| --- | ------ | ----------- |
| PK  | `Id`   | BIGINT      |
|     | `Name` | VARCHAR(56) |

### ItemPhoto

Photos associées à un item. L'image est stockée à l'externe et référencée par son URL; `SortOrder` détermine l'ordre d'affichage (la première étant la photo principale).

|     | Champ       | Type         |
| --- | ----------- | ------------ |
| PK  | `Id`        | BIGINT       |
| FK  | `ItemId`    | BIGINT       |
|     | `Url`       | VARCHAR(500) |
|     | `SortOrder` | SMALLINT     |

### Keyword

Mots-clés réutilisables permettant d'étiqueter les items afin de faciliter la recherche. Chaque libellé est unique.

|     | Champ   | Type        |
| --- | ------- | ----------- |
| PK  | `Id`    | BIGINT      |
|     | `Label` | VARCHAR(50) |

### ItemKeyword

Table d'association entre les items et les mots-clés (relation plusieurs-à-plusieurs).

|        | Champ       | Type   |
| ------ | ----------- | ------ |
| PK, FK | `ItemId`    | BIGINT |
| PK, FK | `KeywordId` | BIGINT |

### Cart

Panier d'achat d'un utilisateur. Regroupe les items qu'il souhaite acheter avant de passer sa commande; `DateUpdated` indique la dernière modification du panier (ajout ou retrait d'un item).

|     | Champ         | Type        |
| --- | ------------- | ----------- |
| PK  | `Id`          | BIGINT      |
| FK  | `UserId`      | BIGINT      |
|     | `DateUpdated` | TIMESTAMPTZ |

### CartItem

Table d'association entre un panier et les items qu'il contient (relation plusieurs-à-plusieurs). `DateAdded` conserve le moment où l'item a été ajouté au panier.

|        | Champ       | Type        |
| ------ | ----------- | ----------- |
| PK, FK | `CartId`    | BIGINT      |
| PK, FK | `ItemId`    | BIGINT      |
|        | `DateAdded` | TIMESTAMPTZ |

### Order

Commande passée par un utilisateur à partir de son panier. Conserve les montants calculés au moment du paiement (sous-total, TPS, TVQ et total), la devise et la date du paiement, afin que la commande reste exacte même si les prix des items changent par la suite.

|     | Champ         | Type           |
| --- | ------------- | -------------- |
| PK  | `Id`          | BIGINT         |
| FK  | `UserId`      | BIGINT         |
| FK  | `CartId`      | BIGINT         |
|     | `Subtotal`    | DECIMAL(10, 2) |
|     | `GST`         | DECIMAL(10, 2) |
|     | `QST`         | DECIMAL(10, 2) |
|     | `Total`       | DECIMAL(10, 2) |
|     | `Currency`    | CHAR(3)        |
|     | `DatePayment` | TIMESTAMPTZ    |
