"""Items à vendre : recherche publique et gestion par le vendeur."""

from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    UrlConstraints,
)
from pydantic_core import Url
from sqlalchemy import Select, delete, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ventes_de_garage_api.auth import CurrentUser, OptionalUser
from ventes_de_garage_api.db import SessionDep
from ventes_de_garage_api.fields import Cents, LongText
from ventes_de_garage_api.models import (
    Category,
    GarageSale,
    GarageSaleStatus,
    GarageSaleStatusName,
    Item,
    ItemCondition,
    ItemKeyword,
    ItemParticipation,
    ItemPhoto,
    ItemStatus,
    ItemStatusName,
    Keyword,
    Participation,
    ParticipationStatus,
    RegistrationStatusName,
    SaleMode,
    User,
)
from ventes_de_garage_api.references import reference_id
from ventes_de_garage_api.routes.participations import ACTIVE_STATUSES

router = APIRouter(tags=["items"])

# Une vente à ces statuts peut encore recevoir des items.
ACTIVE_SALE_STATUSES = (GarageSaleStatusName.OPEN, GarageSaleStatusName.ONGOING)

# Les images sont stockées à l'externe : l'API conserve seulement leur adresse.
PhotoUrl = Annotated[
    Url,
    UrlConstraints(max_length=500, allowed_schemes=["https"], host_required=True),
    AfterValidator(str),
]
KeywordLabel = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, min_length=1, max_length=50
    ),
]


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class ItemIn(BaseModel):
    category_id: int
    title: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)
    ]
    description: LongText = ""
    # En cents.
    price: Cents
    condition: ItemCondition
    sale_mode: SaleMode
    # Dans l'ordre d'affichage : la première est la photo principale.
    photos: Annotated[list[PhotoUrl], Field(max_length=10)] = []
    keywords: Annotated[set[KeywordLabel], Field(max_length=20)] = set()


class ItemStatusIn(BaseModel):
    # Les autres statuts dépendent des commandes.
    status: Literal[ItemStatusName.AVAILABLE, ItemStatusName.WITHDRAWN]


class ItemOut(BaseModel):
    id: int
    user_id: int
    category: CategoryOut
    title: str
    description: str
    # En cents.
    price: int
    condition: str
    status: str
    sale_mode: str
    photos: list[str]
    keywords: list[str]
    # Inscriptions où l'item est offert.
    participation_ids: list[int]
    date_creation: datetime


class SearchParams(BaseModel):
    # Cherché dans le titre, la description et les mots-clés.
    q: Annotated[
        str | None, StringConstraints(strip_whitespace=True, max_length=100)
    ] = None
    category_id: int | None = None
    region_id: int | None = None
    garage_sale_id: int | None = None
    participation_id: int | None = None
    sale_mode: SaleMode | None = None
    min_price: Cents | None = None
    max_price: Cents | None = None
    limit: Annotated[int, Field(ge=1, le=100)] = 50
    offset: Annotated[int, Field(ge=0, le=1_000_000)] = 0


def items_with_details() -> Select[Item, str, Category]:
    return (
        select(Item, ItemStatus.name, Category)
        .join(ItemStatus, Item.item_status_id == ItemStatus.id)
        .join(Category, Item.category_id == Category.id)
    )


def offered_participations() -> Select[int, int]:
    """Item et inscription, seulement là où le public peut voir l'item."""
    return (
        select(ItemParticipation.item_id, Participation.id)
        .join(Participation, ItemParticipation.participation_id == Participation.id)
        .join(
            ParticipationStatus,
            Participation.participation_status_id == ParticipationStatus.id,
        )
        .join(GarageSale, Participation.garage_sale_id == GarageSale.id)
        .join(GarageSaleStatus, GarageSale.garage_sale_status_id == GarageSaleStatus.id)
        .where(
            ParticipationStatus.name == RegistrationStatusName.APPROVED,
            GarageSaleStatus.name.in_(ACTIVE_SALE_STATUSES),
        )
    )


def items_out(
    session: Session, rows: Sequence[tuple[Item, str, Category]], *, public: bool
) -> list[ItemOut]:
    """Ajoute photos, mots-clés et inscriptions, en une requête chacun (pas de N+1).

    En public, seules les inscriptions visibles sur la carte sont incluses.
    """
    ids = [item.id for item, _, _ in rows]
    photos: dict[int, list[str]] = defaultdict(list)
    for item_id, url in session.execute(
        select(ItemPhoto.item_id, ItemPhoto.url)
        .where(ItemPhoto.item_id.in_(ids))
        .order_by(ItemPhoto.sort_order, ItemPhoto.id)
    ):
        photos[item_id].append(url)
    keywords: dict[int, list[str]] = defaultdict(list)
    for item_id, label in session.execute(
        select(ItemKeyword.item_id, Keyword.label)
        .join(Keyword, Keyword.id == ItemKeyword.keyword_id)
        .where(ItemKeyword.item_id.in_(ids))
        .order_by(Keyword.label)
    ):
        keywords[item_id].append(label)
    links = (
        offered_participations()
        if public
        else select(ItemParticipation.item_id, ItemParticipation.participation_id)
    )
    participations: dict[int, list[int]] = defaultdict(list)
    for item_id, participation_id in session.execute(
        links.where(ItemParticipation.item_id.in_(ids)).order_by(
            ItemParticipation.participation_id
        )
    ):
        participations[item_id].append(participation_id)

    return [
        ItemOut(
            id=item.id,
            user_id=item.user_id,
            category=CategoryOut.model_validate(category),
            title=item.title,
            description=item.description,
            price=item.price,
            condition=item.condition,
            status=status_name,
            sale_mode=item.sale_mode,
            photos=photos[item.id],
            keywords=keywords[item.id],
            participation_ids=participations[item.id],
            date_creation=item.date_creation,
        )
        for item, status_name, category in rows
    ]


def _own_item_out(session: Session, item_id: int) -> ItemOut:
    rows = session.execute(items_with_details().where(Item.id == item_id)).tuples()
    return items_out(session, rows.all(), public=False)[0]


def _get_own_editable_item(session: Session, user: User, item_id: int) -> Item:
    """Verrouille l'item : il ne peut pas être acheté pendant la modification."""
    row = session.execute(
        select(Item, ItemStatus.name)
        .join(ItemStatus, Item.item_status_id == ItemStatus.id)
        .where(Item.id == item_id, Item.user_id == user.id)
        .with_for_update(of=Item)
    ).one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Cet item n'existe pas.")
    item, status_name = row
    if status_name not in (ItemStatusName.AVAILABLE, ItemStatusName.WITHDRAWN):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"Cet item est {status_name} : il ne peut plus être modifié.",
        )
    return item


def _save_item(session: Session, item: Item, body: ItemIn) -> None:
    if session.get(Category, body.category_id) is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Cette catégorie n'existe pas.",
        )
    for field, value in body.model_dump(exclude={"photos", "keywords"}).items():
        setattr(item, field, value)
    session.add(item)
    session.flush()

    session.execute(delete(ItemPhoto).where(ItemPhoto.item_id == item.id))
    session.add_all(
        ItemPhoto(item_id=item.id, url=url, sort_order=position)
        for position, url in enumerate(body.photos)
    )
    session.execute(delete(ItemKeyword).where(ItemKeyword.item_id == item.id))
    # Ordre fixe : deux requêtes simultanées ne peuvent pas se bloquer l'une l'autre.
    session.add_all(
        ItemKeyword(item_id=item.id, keyword_id=_get_or_add_keyword(session, label))
        for label in sorted(body.keywords)
    )
    session.commit()


def _get_or_add_keyword(session: Session, label: str) -> int:
    query = select(Keyword.id).where(Keyword.label == label)
    keyword_id = session.scalar(query)
    if keyword_id is not None:
        return keyword_id
    try:
        with session.begin_nested():
            keyword = Keyword(label=label)
            session.add(keyword)
            session.flush()
            return keyword.id
    except IntegrityError:
        # Une autre requête vient de créer le même mot-clé.
        return session.scalars(query).one()


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(session: SessionDep) -> list[Category]:
    return list(session.scalars(select(Category).order_by(Category.id)))


@router.get("/items")
def search_items(
    params: Annotated[SearchParams, Query()], session: SessionDep
) -> list[ItemOut]:
    """Items disponibles dans les ventes de garage ouvertes ou en cours."""
    offered = offered_participations()
    if params.region_id is not None:
        offered = offered.where(GarageSale.region_id == params.region_id)
    if params.garage_sale_id is not None:
        offered = offered.where(GarageSale.id == params.garage_sale_id)
    if params.participation_id is not None:
        offered = offered.where(Participation.id == params.participation_id)

    query = items_with_details().where(
        ItemStatus.name == ItemStatusName.AVAILABLE,
        Item.id.in_(offered.with_only_columns(ItemParticipation.item_id)),
    )
    if params.q:
        with_keyword = (
            select(ItemKeyword.item_id)
            .join(Keyword, Keyword.id == ItemKeyword.keyword_id)
            .where(Keyword.label.contains(params.q.lower(), autoescape=True))
        )
        query = query.where(
            or_(
                Item.title.icontains(params.q, autoescape=True),
                Item.description.icontains(params.q, autoescape=True),
                Item.id.in_(with_keyword),
            )
        )
    if params.category_id is not None:
        query = query.where(Item.category_id == params.category_id)
    if params.sale_mode is not None:
        query = query.where(Item.sale_mode == params.sale_mode)
    if params.min_price is not None:
        query = query.where(Item.price >= params.min_price)
    if params.max_price is not None:
        query = query.where(Item.price <= params.max_price)

    rows = session.execute(
        query.order_by(Item.date_creation.desc(), Item.id.desc())
        .limit(params.limit)
        .offset(params.offset)
    ).tuples()
    return items_out(session, rows.all(), public=True)


@router.get("/users/me/items")
def list_my_items(user: CurrentUser, session: SessionDep) -> list[ItemOut]:
    rows = session.execute(
        items_with_details()
        .where(Item.user_id == user.id)
        .order_by(Item.date_creation.desc(), Item.id.desc())
    ).tuples()
    return items_out(session, rows.all(), public=False)


@router.get("/items/{item_id}")
def get_item(item_id: int, user: OptionalUser, session: SessionDep) -> ItemOut:
    """Détail d'un item. Le public le voit s'il est offert et n'est pas retiré."""
    rows = (
        session.execute(items_with_details().where(Item.id == item_id)).tuples().all()
    )
    if rows:
        item, status_name, _ = rows[0]
        if user is not None and item.user_id == user.id:
            return items_out(session, rows, public=False)[0]
        [result] = items_out(session, rows, public=True)
        if result.participation_ids and status_name != ItemStatusName.WITHDRAWN:
            return result
    raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Cet item n'existe pas.")


@router.post("/items", status_code=status.HTTP_201_CREATED)
def create_item(body: ItemIn, user: CurrentUser, session: SessionDep) -> ItemOut:
    """Crée l'item. Il devient public une fois offert dans une vente de garage."""
    item = Item(
        user_id=user.id,
        item_status_id=reference_id(session, ItemStatus, ItemStatusName.AVAILABLE),
        date_creation=datetime.now(UTC),
    )
    _save_item(session, item, body)
    return _own_item_out(session, item.id)


@router.put(
    "/items/{item_id}",
    responses={status.HTTP_409_CONFLICT: {"description": "Item réservé ou vendu"}},
)
def update_item(
    item_id: int, body: ItemIn, user: CurrentUser, session: SessionDep
) -> ItemOut:
    """Remplace l'item au complet, y compris ses photos et ses mots-clés."""
    item = _get_own_editable_item(session, user, item_id)
    _save_item(session, item, body)
    return _own_item_out(session, item_id)


@router.put(
    "/items/{item_id}/status",
    responses={status.HTTP_409_CONFLICT: {"description": "Item réservé ou vendu"}},
)
def change_item_status(
    item_id: int, body: ItemStatusIn, user: CurrentUser, session: SessionDep
) -> ItemOut:
    """Retire l'item de la vente, ou le remet en vente."""
    item = _get_own_editable_item(session, user, item_id)
    item.item_status_id = reference_id(session, ItemStatus, body.status)
    session.commit()
    return _own_item_out(session, item_id)


@router.put(
    "/items/{item_id}/participations/{participation_id}",
    responses={
        status.HTTP_409_CONFLICT: {"description": "Item ou inscription inactif"}
    },
)
def offer_item(
    item_id: int, participation_id: int, user: CurrentUser, session: SessionDep
) -> ItemOut:
    """Offre l'item dans une vente de garage où le vendeur est inscrit."""
    _get_own_editable_item(session, user, item_id)
    row = session.execute(
        select(ParticipationStatus.name, GarageSaleStatus.name)
        .select_from(Participation)
        .join(
            ParticipationStatus,
            Participation.participation_status_id == ParticipationStatus.id,
        )
        .join(GarageSale, Participation.garage_sale_id == GarageSale.id)
        .join(GarageSaleStatus, GarageSale.garage_sale_status_id == GarageSaleStatus.id)
        .where(Participation.id == participation_id, Participation.user_id == user.id)
    ).one_or_none()
    if row is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, detail="Cette inscription n'existe pas."
        )
    participation_status, sale_status = row
    if (
        participation_status not in ACTIVE_STATUSES
        or sale_status not in ACTIVE_SALE_STATUSES
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Cette inscription n'est plus active."
        )
    if session.get(ItemParticipation, (item_id, participation_id)) is None:
        session.add(
            ItemParticipation(
                item_id=item_id,
                participation_id=participation_id,
                date_added=datetime.now(UTC),
            )
        )
        session.commit()
    return _own_item_out(session, item_id)


@router.delete(
    "/items/{item_id}/participations/{participation_id}",
    responses={status.HTTP_409_CONFLICT: {"description": "Item réservé ou vendu"}},
)
def stop_offering_item(
    item_id: int, participation_id: int, user: CurrentUser, session: SessionDep
) -> ItemOut:
    _get_own_editable_item(session, user, item_id)
    session.execute(
        delete(ItemParticipation).where(
            ItemParticipation.item_id == item_id,
            ItemParticipation.participation_id == participation_id,
        )
    )
    session.commit()
    return _own_item_out(session, item_id)
