### Users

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

|     | Champ       | Type        |
| --- | ----------- | ----------- |
| PK  | `Id`        | BIGINT      |
| FK  | `UserId`    | BIGINT      |
|     | `Token`     | CHAR(30)    |
|     | `CreatedAt` | TIMESTAMPTZ |
|     | `UsedAt`    | TIMESTAMPTZ |
|     | `ExpiresAt` | TIMESTAMPTZ |

### Permission

|     | Champ   | Type        |
| --- | ------- | ----------- |
| PK  | `Id`    | BIGINT      |
|     | `Code`  | VARCHAR(64) |
|     | `Title` | TEXT        |

### Role

|     | Champ         | Type         |
| --- | ------------- | ------------ |
| PK  | `Id`          | BIGINT       |
|     | `Code`        | VARCHAR(64)  |
|     | `Title`       | VARCHAR(64)  |
|     | `Description` | VARCHAR(255) |

### RolePermission

| Champ  | Champ          | Type   |
| ------ | -------------- | ------ |
| PK, FK | `RoleId`       | BIGINT |
| PK, FK | `PermissionId` | BIGINT |

### UserRole

|     | Champ          | Type        |
| --- | -------------- | ----------- |
| PK  | `Id`           | BIGINT      |
| FK  | `UserId`       | BIGINT      |
| FK  | `RoleId`       | BIGINT      |
| FK  | `RegionId`     | BIGINT      |
| FK  | `AssignedBy`   | BIGINT      |
|     | `DateAssigned` | TIMESTAMPTZ |

### Region

|     | Champ  | Type        |
| --- | ------ | ----------- |
| PK  | `Id`   | BIGINT      |
|     | `Name` | VARCHAR(96) |

### RegionPostalCodePrefix

|        | Champ    | Type    |
| ------ | -------- | ------- |
| PK, FK | RegionId | BIGINT  |
| PK     | Prefix   | CHAR(3) |

### GarageSale

|     | Champ       | Type        |
| --- | ----------- | ----------- |
| PK  | `Id`        | BIGINT      |
| FK  | `RegionId`  | BIGINT      |
|     | `Title`     | VARCHAR(96) |
|     | `Status`    | VARCHAR(96) |
|     | `DateStart` | TIMESTAMPTZ |
|     | `DateEnd`   | TIMESTAMPTZ |

### Participation

|     | Champ          | Type        |
| --- | -------------- | ----------- |
| PK  | `Id`           | BIGINT      |
| FK  | `UserId`       | BIGINT      |
| FK  | `GarageSaleId` | BIGINT      |
|     | `Address`      | VARCHAR(96) |
|     | `PostalCode`   | char(6)     |
|     | `HourOpening`  | TIME        |
|     | `HourClosing`  | TIME        |
|     | `Description`  | TEXT        |
|     | `Status`       | VARCHAR(96) |
