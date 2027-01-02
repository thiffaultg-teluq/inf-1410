from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from ventes_de_garage_api.grant_admin import grant_admin
from ventes_de_garage_api.models import Permission, Region, User, UserRole
from ventes_de_garage_api.permissions import PermissionCode, has_permission

Connecter = Callable[[str], TestClient]


@pytest.fixture
def region_ids(session: Session) -> list[int]:
    regions = [Region(name="Valleyfield"), Region(name="Beauharnois")]
    session.add_all(regions)
    session.flush()
    ids = [region.id for region in regions]
    session.commit()
    return ids


def identifiant(client: TestClient) -> int:
    user_id: int = client.get("/api/users/me").json()["id"]
    return user_id


def test_codes_identiques_a_la_migration(session: Session) -> None:
    assert set(session.scalars(select(Permission.code))) == set(PermissionCode)


def test_attribuer_puis_retirer_un_role(
    admin: TestClient, connecter: Connecter, region_ids: list[int]
) -> None:
    bob = connecter("Bob")
    bob_id = identifiant(bob)

    response = admin.post(
        f"/api/users/{bob_id}/roles",
        json={"role_code": "regional_manager", "region_id": region_ids[0]},
    )

    assert response.status_code == 201
    [role] = bob.get("/api/users/me/roles").json()
    assert role["role_code"] == "regional_manager"
    assert role["region_id"] == region_ids[0]
    assert role["permissions"] == ["manage_garage_sales", "moderate_participations"]

    response = admin.delete(f"/api/users/{bob_id}/roles/{role['id']}")

    assert response.status_code == 204
    assert bob.get("/api/users/me/roles").json() == []


def test_portee_limitee_a_une_region(
    admin: TestClient,
    connecter: Connecter,
    session: Session,
    region_ids: list[int],
) -> None:
    bob_id = identifiant(connecter("Bob"))
    admin.post(
        f"/api/users/{bob_id}/roles",
        json={"role_code": "regional_manager", "region_id": region_ids[0]},
    )
    bob = session.get(User, bob_id)
    permission = PermissionCode.MANAGE_GARAGE_SALES

    assert has_permission(session, bob, permission, region_ids[0])
    assert not has_permission(session, bob, permission, region_ids[1])
    assert not has_permission(session, bob, permission)
    assert not has_permission(
        session, bob, PermissionCode.MANAGE_REGIONS, region_ids[0]
    )


@pytest.mark.parametrize("region", [False, True])
def test_role_deja_attribue(
    admin: TestClient, connecter: Connecter, region_ids: list[int], region: bool
) -> None:
    url = f"/api/users/{identifiant(connecter('Bob'))}/roles"
    role = {
        "role_code": "regional_manager",
        "region_id": region_ids[0] if region else None,
    }

    assert admin.post(url, json=role).status_code == 201
    assert admin.post(url, json=role).status_code == 409


@pytest.mark.parametrize(
    "role", [{"role_code": "roi"}, {"role_code": "admin", "region_id": 999}]
)
def test_role_ou_region_inexistant(
    admin: TestClient, role: dict[str, str | int]
) -> None:
    response = admin.post(f"/api/users/{identifiant(admin)}/roles", json=role)

    assert response.status_code == 422


def test_un_admin_garde_ses_propres_roles(admin: TestClient) -> None:
    [role] = admin.get("/api/users/me/roles").json()

    response = admin.delete(f"/api/users/{identifiant(admin)}/roles/{role['id']}")

    assert response.status_code == 409


def test_role_d_un_autre_utilisateur(admin: TestClient, connecter: Connecter) -> None:
    [role] = admin.get("/api/users/me/roles").json()
    bob_id = identifiant(connecter("Bob"))

    response = admin.delete(f"/api/users/{bob_id}/roles/{role['id']}")

    assert response.status_code == 404


def test_trouver_un_utilisateur(admin: TestClient, connecter: Connecter) -> None:
    connecter("Bob")

    trouves = admin.get("/api/users", params={"email": "BOB@example.com"}).json()

    assert [user["first_name"] for user in trouves] == ["Bob"]
    assert admin.get("/api/users", params={"email": "x@example.com"}).json() == []


def test_reserve_aux_administrateurs(client: TestClient, connecter: Connecter) -> None:
    bob = connecter("Bob")
    url = f"/api/users/{identifiant(bob)}/roles"
    role = {"role_code": "admin"}

    assert client.post(url, json=role).status_code == 401
    assert bob.post(url, json=role).status_code == 403
    assert bob.get(url).status_code == 403
    assert bob.get("/api/roles").status_code == 403
    assert bob.get("/api/users?email=bob@example.com").status_code == 403


def test_nommer_un_admin_deux_fois(admin: TestClient, session: Session) -> None:
    grant_admin(session, "admin@example.com")

    assert session.scalar(select(func.count()).select_from(UserRole)) == 1


def test_nommer_un_admin_sans_compte(session: Session) -> None:
    with pytest.raises(SystemExit, match="Aucun compte"):
        grant_admin(session, "inconnu@example.com")
