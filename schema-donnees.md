## Diagrammes entité-relation

Le schéma est d'abord présenté dans un diagramme complet, puis découpé en cinq diagrammes thématiques plus faciles à lire. Les tables centrales (`User`, `Item`, `Participation`, `Order`, `SellerOrder`) apparaissent dans plusieurs diagrammes : ce sont les points de jonction entre les thèmes.

Lecture d'un lien : `A ||--o{ B` signifie qu'un `A` est lié à zéro ou plusieurs `B`, et que chaque `B` est lié à exactement un `A`. Symboles : `||` exactement un, `|o` zéro ou un, `o{` zéro ou plusieurs, `|{` un ou plusieurs. Un trait plein (`--`) indique une relation identifiante (la clé étrangère fait partie de la clé primaire); un pointillé (`..`), une relation non identifiante. L'étiquette de chaque lien décrit la relation. Les clés étrangères, qui suivent toutes la convention `[Rôle]<TableCible>Id` (ex. `ItemId`, `BuyerUserId`, `AssignedByUserId`), figurent dans la colonne « Référence » des tableaux.

### Vue d'ensemble

```mermaid
erDiagram
    %% Utilisateurs, rôles et permissions
    User ||..o{ PasswordReset : "demande"
    User ||..o{ UserRole : "reçoit"
    User ||..o{ UserRole : "attribue"
    Role ||..o{ UserRole : "est attribué via"
    Region |o..o{ UserRole : "limite la portée de"
    Role ||--o{ RolePermission : "accorde"
    Permission ||--o{ RolePermission : "est accordée via"

    %% Régions et ventes de garage
    Region ||--o{ RegionPostalCodePrefix : "couvre"
    Region ||..o{ GarageSale : "accueille"
    GarageSaleStatus ||..o{ GarageSale : "qualifie"
    User ||..o{ Participation : "s'inscrit"
    GarageSale ||..o{ Participation : "reçoit"
    ParticipationStatus ||..o{ Participation : "qualifie"

    %% Items
    User ||..o{ Item : "met en vente"
    Category ||..o{ Item : "classe"
    ItemStatus ||..o{ Item : "qualifie"
    Item ||--o{ ItemParticipation : "est offert dans"
    Participation ||--o{ ItemParticipation : "offre"
    Item ||..o{ ItemPhoto : "est illustré par"
    Item ||--o{ ItemKeyword : "est étiqueté par"
    Keyword ||--o{ ItemKeyword : "étiquette"

    %% Panier et commandes
    User ||--o| SellerAccount : "possède"
    User ||..o| Cart : "possède"
    Cart ||--o{ CartItem : "contient"
    Item ||--o{ CartItem : "est ajouté à"
    User |o..o{ Order : "achète"
    OrderStatus ||..o{ Order : "qualifie"
    Order ||..|{ SellerOrder : "se divise en"
    User ||..o{ SellerOrder : "vend"
    Participation ||..o{ SellerOrder : "lieu de récupération"
    SellerOrderStatus ||..o{ SellerOrder : "qualifie"
    SellerOrder ||..|{ OrderItem : "contient"
    Item ||..o{ OrderItem : "est vendu comme"

    %% Paiements et remboursements
    User ||..o{ Payment : "effectue"
    Participation |o..o{ Payment : "frais payés par"
    Order |o..o{ Payment : "payée par"
    PaymentStatus ||..o{ Payment : "qualifie"
    Payment ||..o{ Refund : "est remboursé par"
    SellerOrder |o..o{ Refund : "est remboursée par"
    User ||..o{ Refund : "demande"
```

### Utilisateurs, rôles et permissions

Un utilisateur reçoit des rôles, éventuellement limités à une région, et chaque rôle regroupe des permissions.

```mermaid
erDiagram
    User ||..o{ PasswordReset : "demande"
    User ||..o{ UserRole : "reçoit"
    User ||..o{ UserRole : "attribue"
    Role ||..o{ UserRole : "est attribué via"
    Region |o..o{ UserRole : "limite la portée de"
    Role ||--o{ RolePermission : "accorde"
    Permission ||--o{ RolePermission : "est accordée via"
```

### Régions et ventes de garage

Une région couvre des préfixes de code postal et accueille des ventes de garage, auxquelles les utilisateurs s'inscrivent.

```mermaid
erDiagram
    Region ||--o{ RegionPostalCodePrefix : "couvre"
    Region ||..o{ GarageSale : "accueille"
    GarageSaleStatus ||..o{ GarageSale : "qualifie"
    User ||..o{ Participation : "s'inscrit"
    GarageSale ||..o{ Participation : "reçoit"
    ParticipationStatus ||..o{ Participation : "qualifie"
```

### Items

Un item appartient à un vendeur, est classé dans une catégorie, peut être offert dans plusieurs ventes de garage et porte des photos et des mots-clés.

```mermaid
erDiagram
    User ||..o{ Item : "met en vente"
    Category ||..o{ Item : "classe"
    ItemStatus ||..o{ Item : "qualifie"
    Item ||--o{ ItemParticipation : "est offert dans"
    Participation ||--o{ ItemParticipation : "offre"
    Item ||..o{ ItemPhoto : "est illustré par"
    Item ||--o{ ItemKeyword : "est étiqueté par"
    Keyword ||--o{ ItemKeyword : "étiquette"
```

### Panier et commandes

L'acheteur remplit son panier; à la caisse, une commande est créée puis divisée en une partie par vendeur, chacune contenant les items vendus.

```mermaid
erDiagram
    User ||--o| SellerAccount : "possède"
    User ||..o| Cart : "possède"
    Cart ||--o{ CartItem : "contient"
    Item ||--o{ CartItem : "est ajouté à"
    User |o..o{ Order : "achète"
    OrderStatus ||..o{ Order : "qualifie"
    Order ||..|{ SellerOrder : "se divise en"
    User ||..o{ SellerOrder : "vend"
    Participation ||..o{ SellerOrder : "lieu de récupération"
    SellerOrderStatus ||..o{ SellerOrder : "qualifie"
    SellerOrder ||..|{ OrderItem : "contient"
    Item ||..o{ OrderItem : "est vendu comme"
```

### Paiements et remboursements

Un paiement règle soit les frais d'inscription d'une participation, soit une commande en ligne; il peut être remboursé en tout ou pour la partie d'un seul vendeur.

```mermaid
erDiagram
    User ||..o{ Payment : "effectue"
    Participation |o..o{ Payment : "frais payés par"
    Order |o..o{ Payment : "payée par"
    PaymentStatus ||..o{ Payment : "qualifie"
    Payment ||..o{ Refund : "est remboursé par"
    SellerOrder |o..o{ Refund : "est remboursée par"
    User ||..o{ Refund : "demande"
```

`StripeEvent` n'a aucune relation : c'est un journal autonome des webhooks Stripe.

## Tables

### User

Comptes des utilisateurs de la plateforme. Contient les informations d'identité, l'adresse courriel servant à la connexion, le mot de passe haché ainsi que la date du dernier changement de mot de passe. `StripeCustomerId` (facultatif) référence le client Stripe associé à l'utilisateur afin de le réutiliser d'un paiement à l'autre.

|     | Champ               | Type                 | Référence |
| --- | ------------------- | -------------------- | --------- |
| PK  | `Id`                | BIGINT               |           |
|     | `FirstName`         | VARCHAR(96)          |           |
|     | `LastName`          | VARCHAR(96)          |           |
|     | `Email`             | VARCHAR(160)         |           |
|     | `Password`          | VARCHAR(255)         |           |
|     | `PasswordChangedOn` | TIMESTAMPTZ          |           |
|     | `StripeCustomerId`  | VARCHAR(255), UNIQUE |           |
|     | `DateCreation`      | TIMESTAMPTZ          |           |

### PasswordReset

Demandes de réinitialisation de mot de passe. Chaque demande génère un jeton unique lié à un utilisateur, valide jusqu'à sa date d'expiration et utilisable une seule fois (`UsedAt`).

|     | Champ       | Type        | Référence |
| --- | ----------- | ----------- | --------- |
| PK  | `Id`        | BIGINT      |           |
| FK  | `UserId`    | BIGINT      | `User.Id` |
|     | `Token`     | CHAR(30)    |           |
|     | `CreatedAt` | TIMESTAMPTZ |           |
|     | `UsedAt`    | TIMESTAMPTZ |           |
|     | `ExpiresAt` | TIMESTAMPTZ |           |

### Permission

Liste des actions élémentaires autorisables dans l'application (ex. créer une vente de garage, modérer une participation). Le `Code` est utilisé par le code applicatif pour vérifier les droits.

|     | Champ   | Type        | Référence |
| --- | ------- | ----------- | --------- |
| PK  | `Id`    | BIGINT      |           |
|     | `Code`  | VARCHAR(64) |           |
|     | `Title` | TEXT        |           |

### Role

Rôles attribuables aux utilisateurs (ex. administrateur, responsable régional, participant). Un rôle regroupe un ensemble de permissions.

|     | Champ         | Type         | Référence |
| --- | ------------- | ------------ | --------- |
| PK  | `Id`          | BIGINT       |           |
|     | `Code`        | VARCHAR(64)  |           |
|     | `Title`       | VARCHAR(64)  |           |
|     | `Description` | VARCHAR(255) |           |

### RolePermission

Table d'association entre les rôles et les permissions (relation plusieurs-à-plusieurs). Définit quelles permissions sont accordées par chaque rôle.

|        | Champ          | Type   | Référence       |
| ------ | -------------- | ------ | --------------- |
| PK, FK | `RoleId`       | BIGINT | `Role.Id`       |
| PK, FK | `PermissionId` | BIGINT | `Permission.Id` |

### UserRole

Attribution d'un rôle à un utilisateur, optionnellement limitée à une région. Conserve l'utilisateur ayant fait l'attribution (`AssignedByUserId`) et la date, à des fins de traçabilité.

|     | Champ              | Type        | Référence   |
| --- | ------------------ | ----------- | ----------- |
| PK  | `Id`               | BIGINT      |             |
| FK  | `UserId`           | BIGINT      | `User.Id`   |
| FK  | `RoleId`           | BIGINT      | `Role.Id`   |
| FK  | `RegionId`         | BIGINT      | `Region.Id` |
| FK  | `AssignedByUserId` | BIGINT      | `User.Id`   |
|     | `DateAssigned`     | TIMESTAMPTZ |             |

### Region

Régions géographiques dans lesquelles sont organisées les ventes de garage. Sert aussi à délimiter la portée des rôles régionaux.

|     | Champ  | Type        | Référence |
| --- | ------ | ----------- | --------- |
| PK  | `Id`   | BIGINT      |           |
|     | `Name` | VARCHAR(96) |           |

### RegionPostalCodePrefix

Préfixes de code postal (3 premiers caractères, RTA) couverts par chaque région. Permet de déterminer automatiquement la région d'une adresse à partir de son code postal.

|        | Champ      | Type    | Référence   |
| ------ | ---------- | ------- | ----------- |
| PK, FK | `RegionId` | BIGINT  | `Region.Id` |
| PK     | `Prefix`   | CHAR(3) |             |

### GarageSale

Événements de vente de garage organisés dans une région, sur une période donnée. Le statut indique l'état de l'événement (ex. brouillon, ouvert aux inscriptions, en cours, terminé). `RegistrationFee` est le montant (en cents, avant taxes) que doit payer un vendeur pour s'y inscrire.

|     | Champ                | Type        | Référence             |
| --- | -------------------- | ----------- | --------------------- |
| PK  | `Id`                 | BIGINT      |                       |
| FK  | `RegionId`           | BIGINT      | `Region.Id`           |
|     | `Title`              | VARCHAR(96) |                       |
| FK  | `GarageSaleStatusId` | BIGINT      | `GarageSaleStatus.Id` |
|     | `RegistrationFee`    | INTEGER     |                       |
|     | `DateStart`          | TIMESTAMPTZ |                       |
|     | `DateEnd`            | TIMESTAMPTZ |                       |

### GarageSaleStatus

Table de référence des statuts possibles d'un événement de vente de garage (ex. brouillon, ouvert aux inscriptions, en cours, terminé, annulé). Chaque `GarageSale` y est rattachée par `GarageSaleStatusId`. Les valeurs permises sont donc centralisées et peuvent être modifiées sans toucher au schéma.

|     | Champ  | Type        | Référence |
| --- | ------ | ----------- | --------- |
| PK  | `Id`   | BIGINT      |           |
|     | `Name` | VARCHAR(56) |           |

### Participation

Inscription d'un utilisateur à une vente de garage. Précise l'adresse où il tiendra sa vente, ses heures d'ouverture, une description et le statut de l'inscription (ex. en attente de paiement, approuvée, refusée). Les frais d'inscription sont calculés et figés au moment de l'inscription (montants en cents) afin de rester exacts même si `GarageSale.RegistrationFee` ou les taux de taxes changent par la suite. Le paiement lui-même est enregistré dans `Payment`.

|     | Champ                   | Type        | Référence                |
| --- | ----------------------- | ----------- | ------------------------ |
| PK  | `Id`                    | BIGINT      |                          |
| FK  | `UserId`                | BIGINT      | `User.Id`                |
| FK  | `GarageSaleId`          | BIGINT      | `GarageSale.Id`          |
|     | `Address`               | VARCHAR(96) |                          |
|     | `PostalCode`            | char(6)     |                          |
|     | `HourOpening`           | TIME        |                          |
|     | `HourClosing`           | TIME        |                          |
|     | `Description`           | TEXT        |                          |
| FK  | `ParticipationStatusId` | BIGINT      | `ParticipationStatus.Id` |
|     | `FeeSubtotal`           | INTEGER     |                          |
|     | `FeeGST`                | INTEGER     |                          |
|     | `FeeQST`                | INTEGER     |                          |
|     | `FeeTotal`              | INTEGER     |                          |

### ParticipationStatus

Table de référence des statuts possibles d'une inscription à une vente de garage (ex. en attente de paiement, approuvée, refusée, annulée). Une inscription est créée « en attente de paiement » et passe à « approuvée » lorsque le webhook Stripe confirme le paiement des frais d'inscription. Chaque `Participation` y est rattachée par `ParticipationStatusId`. Les valeurs permises sont donc centralisées et peuvent être modifiées sans toucher au schéma.

|     | Champ  | Type        | Référence |
| --- | ------ | ----------- | --------- |
| PK  | `Id`   | BIGINT      |           |
|     | `Name` | VARCHAR(56) |           |

### Category

Catégories servant à classer les items mis en vente (ex. meubles, vêtements, électronique).

|     | Champ  | Type        | Référence |
| --- | ------ | ----------- | --------- |
| PK  | `Id`   | BIGINT      |           |
|     | `Name` | VARCHAR(96) |           |

### Item

Objets mis en vente par un utilisateur. Contient la description, le prix demandé (en cents), l'état de l'objet, son statut et son mode de vente. `SaleMode` indique si l'objet peut être acheté en ligne ou seulement sur place; seuls les items offerts en ligne peuvent être ajoutés à un panier. La vente elle-même (prix final, acheteur, date) est enregistrée dans `OrderItem` et `SellerOrder`, que l'achat soit fait en ligne ou sur place. Un item vendu ne doit être ni supprimé ni modifié, afin de préserver l'historique.

|     | Champ          | Type         | Référence       |
| --- | -------------- | ------------ | --------------- |
| PK  | `Id`           | BIGINT       |                 |
| FK  | `UserId`       | BIGINT       | `User.Id`       |
| FK  | `CategoryId`   | BIGINT       | `Category.Id`   |
|     | `Title`        | VARCHAR(150) |                 |
|     | `Description`  | TEXT         |                 |
|     | `Price`        | INTEGER      |                 |
|     | `Condition`    | VARCHAR(20)  |                 |
| FK  | `ItemStatusId` | BIGINT       | `ItemStatus.Id` |
|     | `SaleMode`     | VARCHAR(20)  |                 |
|     | `DateCreation` | TIMESTAMPTZ  |                 |

### ItemParticipation

Table d'association entre les items et les participations (relation plusieurs-à-plusieurs). Indique dans quelles ventes de garage un item est offert, un même item pouvant être proposé à plusieurs ventes successives tant qu'il n'est pas vendu.

|        | Champ             | Type        | Référence          |
| ------ | ----------------- | ----------- | ------------------ |
| PK, FK | `ItemId`          | BIGINT      | `Item.Id`          |
| PK, FK | `ParticipationId` | BIGINT      | `Participation.Id` |
|        | `DateAdded`       | TIMESTAMPTZ |                    |

### ItemStatus

Table de référence des statuts possibles d'un item (ex. disponible, réservé, vendu, retiré). Un item passe à « réservé » pendant le passage à la caisse, puis à « vendu » une fois le paiement confirmé, ou redevient « disponible » si la session de paiement expire. Chaque `Item` y est rattaché par `ItemStatusId`. Les valeurs permises sont donc centralisées et peuvent être modifiées sans toucher au schéma.

|     | Champ  | Type        | Référence |
| --- | ------ | ----------- | --------- |
| PK  | `Id`   | BIGINT      |           |
|     | `Name` | VARCHAR(56) |           |

### ItemPhoto

Photos associées à un item. L'image est stockée à l'externe et référencée par son URL; `SortOrder` détermine l'ordre d'affichage (la première étant la photo principale).

|     | Champ       | Type         | Référence |
| --- | ----------- | ------------ | --------- |
| PK  | `Id`        | BIGINT       |           |
| FK  | `ItemId`    | BIGINT       | `Item.Id` |
|     | `Url`       | VARCHAR(500) |           |
|     | `SortOrder` | SMALLINT     |           |

### Keyword

Mots-clés réutilisables permettant d'étiqueter les items afin de faciliter la recherche. Chaque libellé est unique.

|     | Champ   | Type        | Référence |
| --- | ------- | ----------- | --------- |
| PK  | `Id`    | BIGINT      |           |
|     | `Label` | VARCHAR(50) |           |

### ItemKeyword

Table d'association entre les items et les mots-clés (relation plusieurs-à-plusieurs).

|        | Champ       | Type   | Référence    |
| ------ | ----------- | ------ | ------------ |
| PK, FK | `ItemId`    | BIGINT | `Item.Id`    |
| PK, FK | `KeywordId` | BIGINT | `Keyword.Id` |

### SellerAccount

Compte Stripe Connect d'un vendeur, nécessaire pour qu'il reçoive l'argent de ses ventes en ligne. `ChargesEnabled` et `PayoutsEnabled` sont mis à jour par le webhook `account.updated`; un vendeur ne peut vendre en ligne que si son compte est activé.

|        | Champ             | Type                 | Référence |
| ------ | ----------------- | -------------------- | --------- |
| PK, FK | `UserId`          | BIGINT               | `User.Id` |
|        | `StripeAccountId` | VARCHAR(255), UNIQUE |           |
|        | `ChargesEnabled`  | BOOLEAN              |           |
|        | `PayoutsEnabled`  | BOOLEAN              |           |
|        | `DateCreation`    | TIMESTAMPTZ          |           |

### Cart

Panier d'achat d'un utilisateur (un seul par utilisateur, `UserId` unique). Regroupe les items qu'il souhaite acheter avant de passer à la caisse; `DateUpdated` indique la dernière modification du panier (ajout ou retrait d'un item). Le panier est vidé lorsque le paiement de la commande est confirmé.

|     | Champ          | Type           | Référence |
| --- | -------------- | -------------- | --------- |
| PK  | `Id`           | BIGINT         |           |
| FK  | `UserId`       | BIGINT, UNIQUE | `User.Id` |
|     | `DateCreation` | TIMESTAMPTZ    |           |
|     | `DateUpdated`  | TIMESTAMPTZ    |           |

### CartItem

Table d'association entre un panier et les items qu'il contient (relation plusieurs-à-plusieurs). Chaque item étant un objet unique, il n'y a pas de quantité. `DateAdded` conserve le moment où l'item a été ajouté au panier.

|        | Champ       | Type        | Référence |
| ------ | ----------- | ----------- | --------- |
| PK, FK | `CartId`    | BIGINT      | `Cart.Id` |
| PK, FK | `ItemId`    | BIGINT      | `Item.Id` |
|        | `DateAdded` | TIMESTAMPTZ |           |

### Order

Commande d'un acheteur, pouvant regrouper des items de plusieurs vendeurs. Conserve les montants calculés au moment du passage à la caisse (en cents), afin que la commande reste exacte même si les prix des items changent par la suite. La TPS et la TVQ s'appliquent uniquement aux frais de service de la plateforme (`ServiceFee`), les objets usagés vendus par des particuliers n'étant généralement pas taxables. `Channel` distingue les achats en ligne (`online`) des ventes enregistrées sur place (`in_person`); une vente sur place n'a pas de `Payment` et peut ne pas avoir d'acheteur connu (`BuyerUserId` nul).

Contrainte : `Total = Subtotal + ServiceFee + GST + QST`.

|     | Champ           | Type              | Référence        |
| --- | --------------- | ----------------- | ---------------- |
| PK  | `Id`            | BIGINT            |                  |
| FK  | `BuyerUserId`   | BIGINT (nullable) | `User.Id`        |
| FK  | `OrderStatusId` | BIGINT            | `OrderStatus.Id` |
|     | `Channel`       | VARCHAR(20)       |                  |
|     | `Subtotal`      | INTEGER           |                  |
|     | `ServiceFee`    | INTEGER           |                  |
|     | `GST`           | INTEGER           |                  |
|     | `QST`           | INTEGER           |                  |
|     | `Total`         | INTEGER           |                  |
|     | `Currency`      | CHAR(3)           |                  |
|     | `DateCreation`  | TIMESTAMPTZ       |                  |
|     | `DatePaid`      | TIMESTAMPTZ       |                  |

### OrderStatus

Table de référence des statuts possibles d'une commande (ex. en attente, payée, expirée, annulée, remboursée). Chaque `Order` y est rattachée par `OrderStatusId`.

|     | Champ  | Type        | Référence |
| --- | ------ | ----------- | --------- |
| PK  | `Id`   | BIGINT      |           |
|     | `Name` | VARCHAR(56) |           |

### SellerOrder

Partie d'une commande qui revient à un vendeur. Une commande contenant des items de trois vendeurs génère trois `SellerOrder`. Chacune est préparée, récupérée, payée au vendeur et remboursée indépendamment. `PickupParticipationId` indique la vente de garage où l'acheteur récupère ses items. `ApplicationFee` est la commission retenue par la plateforme et `PayoutAmount` le montant versé au vendeur par un virement Stripe (`StripeTransferId`), effectué une fois la récupération confirmée (`DatePickedUp`).

Contrainte : `PayoutAmount = Subtotal - ApplicationFee`.

|     | Champ                   | Type                 | Référence              |
| --- | ----------------------- | -------------------- | ---------------------- |
| PK  | `Id`                    | BIGINT               |                        |
| FK  | `OrderId`               | BIGINT               | `Order.Id`             |
| FK  | `SellerUserId`          | BIGINT               | `User.Id`              |
| FK  | `PickupParticipationId` | BIGINT               | `Participation.Id`     |
| FK  | `SellerOrderStatusId`   | BIGINT               | `SellerOrderStatus.Id` |
|     | `Subtotal`              | INTEGER              |                        |
|     | `ApplicationFee`        | INTEGER              |                        |
|     | `PayoutAmount`          | INTEGER              |                        |
|     | `StripeTransferId`      | VARCHAR(255), UNIQUE |                        |
|     | `DatePickedUp`          | TIMESTAMPTZ          |                        |

### SellerOrderStatus

Table de référence des statuts possibles de la partie d'une commande revenant à un vendeur (ex. à préparer, prête à récupérer, récupérée, annulée, remboursée). Chaque `SellerOrder` y est rattachée par `SellerOrderStatusId`.

|     | Champ  | Type        | Référence |
| --- | ------ | ----------- | --------- |
| PK  | `Id`   | BIGINT      |           |
|     | `Name` | VARCHAR(56) |           |

### OrderItem

Item vendu dans le cadre d'une commande. Le titre et le prix sont copiés au moment de l'achat afin que l'historique reste exact même si l'item est modifié par la suite. Un index unique partiel sur `ItemId` (pour les commandes non annulées et non expirées) empêche qu'un même item soit vendu deux fois.

|     | Champ           | Type         | Référence        |
| --- | --------------- | ------------ | ---------------- |
| PK  | `Id`            | BIGINT       |                  |
| FK  | `SellerOrderId` | BIGINT       | `SellerOrder.Id` |
| FK  | `ItemId`        | BIGINT       | `Item.Id`        |
|     | `Title`         | VARCHAR(150) |                  |
|     | `UnitPrice`     | INTEGER      |                  |

### Payment

Paiement effectué par l'entremise de Stripe Checkout. Sert à la fois aux frais d'inscription d'un vendeur (`ParticipationId`) et aux commandes en ligne (`OrderId`); exactement un des deux doit être renseigné (contrainte `CHECK`). Aucune donnée de carte n'est conservée, seulement les identifiants Stripe. Le statut est mis à jour uniquement par les webhooks Stripe. Un index unique partiel empêche qu'une même participation ou commande ait plus d'un paiement réussi.

|     | Champ                     | Type                 | Référence          |
| --- | ------------------------- | -------------------- | ------------------ |
| PK  | `Id`                      | BIGINT               |                    |
| FK  | `UserId`                  | BIGINT               | `User.Id`          |
| FK  | `ParticipationId`         | BIGINT (nullable)    | `Participation.Id` |
| FK  | `OrderId`                 | BIGINT (nullable)    | `Order.Id`         |
| FK  | `PaymentStatusId`         | BIGINT               | `PaymentStatus.Id` |
|     | `Amount`                  | INTEGER              |                    |
|     | `Currency`                | CHAR(3)              |                    |
|     | `StripeCheckoutSessionId` | VARCHAR(255), UNIQUE |                    |
|     | `StripePaymentIntentId`   | VARCHAR(255), UNIQUE |                    |
|     | `DateCreation`            | TIMESTAMPTZ          |                    |
|     | `DatePaid`                | TIMESTAMPTZ          |                    |

### PaymentStatus

Table de référence des statuts possibles d'un paiement (ex. en attente, réussi, échoué, expiré, remboursé, partiellement remboursé). Chaque `Payment` y est rattaché par `PaymentStatusId`.

|     | Champ  | Type        | Référence |
| --- | ------ | ----------- | --------- |
| PK  | `Id`   | BIGINT      |           |
|     | `Name` | VARCHAR(56) |           |

### Refund

Remboursements liés à un paiement, par exemple lors de l'annulation d'une vente de garage ou d'un item non récupéré. `SellerOrderId` permet de rembourser uniquement la partie d'un vendeur; si l'argent lui a déjà été versé, `StripeTransferReversalId` référence la reprise du virement. `RequestedByUserId` conserve l'utilisateur ayant demandé le remboursement, à des fins de traçabilité.

|     | Champ                      | Type                 | Référence        |
| --- | -------------------------- | -------------------- | ---------------- |
| PK  | `Id`                       | BIGINT               |                  |
| FK  | `PaymentId`                | BIGINT               | `Payment.Id`     |
| FK  | `SellerOrderId`            | BIGINT (nullable)    | `SellerOrder.Id` |
|     | `Amount`                   | INTEGER              |                  |
|     | `Reason`                   | VARCHAR(255)         |                  |
|     | `StripeRefundId`           | VARCHAR(255), UNIQUE |                  |
|     | `StripeTransferReversalId` | VARCHAR(255), UNIQUE |                  |
| FK  | `RequestedByUserId`        | BIGINT               | `User.Id`        |
|     | `DateCreation`             | TIMESTAMPTZ          |                  |

### StripeEvent

Journal des événements reçus par le webhook Stripe. La clé primaire est l'identifiant de l'événement fourni par Stripe (`evt_...`), ce qui garantit qu'un même événement, que Stripe peut envoyer plusieurs fois, ne soit traité qu'une seule fois. `DateProcessed` reste nulle tant que l'événement n'a pas été traité avec succès.

|     | Champ           | Type         | Référence |
| --- | --------------- | ------------ | --------- |
| PK  | `Id`            | VARCHAR(255) |           |
|     | `Type`          | VARCHAR(100) |           |
|     | `Payload`       | JSONB        |           |
|     | `DateReceived`  | TIMESTAMPTZ  |           |
|     | `DateProcessed` | TIMESTAMPTZ  |           |
