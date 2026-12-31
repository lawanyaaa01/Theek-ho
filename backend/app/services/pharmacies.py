"""Finds the nearest pharmacy that has the patient's medicines, and asks it to keep them.

Search is allowed to be a minute old (availability first). The answer always says when each
pharmacy last updated its stock. An order is a question to a person, so nobody travels for a
number that was wrong.
"""

import hashlib
from collections import defaultdict
from datetime import datetime, time, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import Conflict, NotFound
from app.models import (
    Medicine,
    OrderStatus,
    PatientProfile,
    Pharmacy,
    PharmacyOrder,
    PharmacyStock,
    Product,
    User,
    utc_now,
)
from app.schemas import (
    AreaOut,
    NeededMedicine,
    OrderOut,
    OrderRequest,
    PharmacyMatch,
    PharmacySearch,
    PharmacySearchOut,
    ShelfItem,
)
from app.services import catalog, medicines, profiles, schedule
from app.services.cache import read_cache, write_cache
from app.services.notify import notify
from app.services.stock import match_key

SEARCH_KM = (3, 10, 30)
MAX_NEARBY = 150
MAX_SHOWN = 10
FRESH_FOR = timedelta(hours=24)
CACHE_SECONDS = 60


def tablets_needed(medicine: Medicine, days: int) -> int:
    """Enough for the days asked, but never past the end of the course."""
    if medicine.ends_on:
        days_left = (medicine.ends_on - schedule.local_now().date()).days + 1
        days = min(days, max(days_left, 1))
    return max(schedule.tablets_a_day(medicine), 1) * days


async def find_needed(
    db: AsyncSession, patient_id: UUID, medicine_ids: list[UUID], days: int
) -> list[NeededMedicine]:
    current = await medicines.current_medicines(db, patient_id)
    wanted = [medicine for medicine in current if not medicine_ids or medicine.id in medicine_ids]
    if not wanted:
        raise NotFound("Choose at least one medicine you take now.")
    return [
        NeededMedicine(
            medicine_id=medicine.id,
            name=medicine.name,
            strength=medicine.strength,
            tablets=tablets_needed(medicine, days),
        )
        for medicine in wanted
    ]


def is_open_at(opens_at: time, closes_at: time, now: time) -> bool:
    """Same opening and closing time means open all day. Closing after midnight also works."""
    if opens_at == closes_at:
        return True
    if opens_at < closes_at:
        return opens_at <= now < closes_at
    return now >= opens_at or now < closes_at


async def find_nearby(
    db: AsyncSession, latitude: float, longitude: float, kilometres: int, is_demo: bool
) -> list[tuple[Pharmacy, int]]:
    home = func.ll_to_earth(latitude, longitude)
    place = func.ll_to_earth(Pharmacy.latitude, Pharmacy.longitude)
    metres = kilometres * 1000
    distance = func.earth_distance(home, place)
    rows = await db.execute(
        select(Pharmacy, distance)
        .where(
            # The box uses the map index. The distance then trims its corners.
            func.earth_box(home, metres).op("@>")(place),
            distance <= metres,
            Pharmacy.is_listed,
            Pharmacy.is_demo == is_demo,
        )
        .order_by(distance)
        .limit(MAX_NEARBY)
    )
    return [(pharmacy, round(metres_away)) for pharmacy, metres_away in rows]


async def find_stock(
    db: AsyncSession, pharmacy_ids: list[UUID], keys: set[str]
) -> dict[UUID, dict[str, list[tuple[Product, PharmacyStock]]]]:
    """Reads only the wanted products in the nearby shops, never the whole table."""
    product_ids = list(await db.scalars(select(Product.id).where(Product.match_key.in_(keys))))
    rows = await db.execute(
        select(Product, PharmacyStock)
        .join(Product, Product.id == PharmacyStock.product_id)
        .where(
            PharmacyStock.product_id.in_(product_ids),
            PharmacyStock.pharmacy_id.in_(pharmacy_ids),
            PharmacyStock.quantity > 0,
            PharmacyStock.updated_at > utc_now() - FRESH_FOR,
        )
    )
    shelves: dict[UUID, dict[str, list[tuple[Product, PharmacyStock]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for product, stock in rows:
        shelves[stock.pharmacy_id][product.match_key].append((product, stock))
    return shelves


def pick_from_shelf(
    needed: NeededMedicine, choices: list[tuple[Product, PharmacyStock]]
) -> ShelfItem:
    """The same brand first, then enough tablets, then the lower price."""
    wanted_name = catalog.simplify(needed.name)

    def rank(choice: tuple[Product, PharmacyStock]) -> tuple[bool, bool, int]:
        product, stock = choice
        return (
            stock.quantity < needed.tablets,
            catalog.simplify(product.name) != wanted_name,
            stock.price_paise,
        )

    wanted = f"{needed.name} {needed.strength}".strip()
    if not choices:
        return ShelfItem(
            medicine_id=needed.medicine_id,
            wanted=wanted,
            found=None,
            is_same_brand=False,
            quantity=0,
            status="not_found",
            price_paise=None,
            updated_at=None,
        )
    product, stock = min(choices, key=rank)
    return ShelfItem(
        medicine_id=needed.medicine_id,
        wanted=wanted,
        found=f"{product.name} {product.strength}".strip(),
        is_same_brand=catalog.simplify(product.name) == wanted_name,
        quantity=stock.quantity,
        status="in_stock" if stock.quantity >= needed.tablets else "few_left",
        price_paise=stock.price_paise * needed.tablets,
        updated_at=stock.updated_at,
    )


def to_match(
    pharmacy: Pharmacy,
    metres: int,
    needed: list[NeededMedicine],
    shelf: dict[str, list[tuple[Product, PharmacyStock]]],
) -> PharmacyMatch:
    items = [pick_from_shelf(need, shelf[match_key(need.name, need.strength)]) for need in needed]
    has_everything = all(item.status == "in_stock" for item in items)
    return PharmacyMatch(
        id=pharmacy.id,
        name=pharmacy.name,
        address=pharmacy.address,
        phone=pharmacy.phone,
        latitude=pharmacy.latitude,
        longitude=pharmacy.longitude,
        distance_metres=metres,
        is_open_now=is_open_at(pharmacy.opens_at, pharmacy.closes_at, schedule.local_now().time()),
        opens_at=pharmacy.opens_at,
        closes_at=pharmacy.closes_at,
        delivers=pharmacy.delivers,
        has_everything=has_everything,
        items=items,
        total_paise=sum(item.price_paise for item in items) if has_everything else None,
    )


async def search(db: AsyncSession, patient: User, request: PharmacySearch) -> PharmacySearchOut:
    """Looks close to home first, and goes further only when no shop has everything."""
    profile = await profiles.get_profile(db, patient.id)
    if profile.latitude is None or profile.longitude is None:
        raise Conflict("Tell us where home is first.")
    needed = await find_needed(db, patient.id, request.medicine_ids, request.days)
    cache_key = make_cache_key(profile, needed, patient.is_demo)
    if cached := await read_cache(cache_key, PharmacySearchOut):
        return cached

    keys = {match_key(need.name, need.strength) for need in needed}
    matches: list[PharmacyMatch] = []
    searched_km = SEARCH_KM[0]
    for searched_km in SEARCH_KM:
        nearby = await find_nearby(
            db, profile.latitude, profile.longitude, searched_km, patient.is_demo
        )
        shelves = await find_stock(db, [pharmacy.id for pharmacy, _ in nearby], keys)
        matches = [
            to_match(pharmacy, metres, needed, shelves[pharmacy.id]) for pharmacy, metres in nearby
        ]
        if any(match.has_everything for match in matches):
            break

    useful = [m for m in matches if any(item.status != "not_found" for item in m.items)]
    useful.sort(key=rank_match)
    result = PharmacySearchOut(
        needed=needed, searched_km=searched_km, pharmacies=useful[:MAX_SHOWN]
    )
    await write_cache(cache_key, result, CACHE_SECONDS)
    return result


def rank_match(match: PharmacyMatch) -> tuple[int, int]:
    """Most medicines in one trip first, then the shortest walk."""
    missing = sum(item.status != "in_stock" for item in match.items)
    return missing, match.distance_metres


def make_cache_key(profile: PatientProfile, needed: list[NeededMedicine], is_demo: bool) -> str:
    """Hashed, so Redis never holds a readable home or medicine list as a key."""
    facts = "|".join(
        [
            f"{profile.latitude:.4f},{profile.longitude:.4f},{is_demo}",
            *(f"{need.medicine_id}:{need.name}:{need.strength}:{need.tablets}" for need in needed),
        ]
    )
    return f"pharmacies:{hashlib.sha256(facts.encode()).hexdigest()}"


async def find_area(db: AsyncSession, pin_code: str) -> AreaOut:
    """A rough centre for people who do not share their location: our shops with that PIN."""
    latitude, longitude = (
        await db.execute(
            select(func.avg(Pharmacy.latitude), func.avg(Pharmacy.longitude)).where(
                Pharmacy.pin_code == pin_code, Pharmacy.is_listed
            )
        )
    ).one()
    if latitude is None:
        raise NotFound("We have no pharmacy with that PIN code yet. Use your location instead.")
    return AreaOut(latitude=latitude, longitude=longitude)


async def place_order(
    db: AsyncSession, patient: User, pharmacy_id: UUID, request: OrderRequest
) -> OrderOut:
    pharmacy = await db.get(Pharmacy, pharmacy_id)
    if pharmacy is None or not pharmacy.is_listed or pharmacy.is_demo != patient.is_demo:
        raise NotFound("We could not find that pharmacy.")
    needed = await find_needed(db, patient.id, request.medicine_ids, request.days)
    profile = await profiles.get_profile(db, patient.id)
    if request.wants_delivery and not (pharmacy.delivers and profile.address):
        raise Conflict("Delivery needs a pharmacy that delivers and your address in Settings.")
    order = PharmacyOrder(
        patient_id=patient.id,
        pharmacy_id=pharmacy.id,
        status=OrderStatus.ASKED,
        lines=[need.model_dump(mode="json") for need in needed],
        delivery_address=profile.address if request.wants_delivery else "",
    )
    db.add(order)
    await db.flush()
    if pharmacy.owner_id:
        await notify(
            db,
            pharmacy.owner_id,
            "New request",
            f"{patient.full_name} asks for {len(needed)} medicines.",
            "/pharmacy-desk",
        )
    await db.commit()
    return to_order_out(order, patient.full_name, pharmacy)


def to_order_out(order: PharmacyOrder, patient_name: str, pharmacy: Pharmacy) -> OrderOut:
    return OrderOut(
        id=order.id,
        status=order.status,
        created_at=order.created_at,
        patient_name=patient_name,
        pharmacy_name=pharmacy.name,
        pharmacy_phone=pharmacy.phone,
        lines=[NeededMedicine.model_validate(line) for line in order.lines],
        delivery_address=order.delivery_address,
    )


async def list_orders(
    db: AsyncSession, patient_id: UUID | None = None, pharmacy_id: UUID | None = None
) -> list[OrderOut]:
    query = (
        select(PharmacyOrder, User.full_name, Pharmacy)
        .join(User, User.id == PharmacyOrder.patient_id)
        .join(Pharmacy, Pharmacy.id == PharmacyOrder.pharmacy_id)
        .order_by(PharmacyOrder.created_at.desc())
        .limit(50)
    )
    if patient_id:
        query = query.where(PharmacyOrder.patient_id == patient_id)
    if pharmacy_id:
        query = query.where(PharmacyOrder.pharmacy_id == pharmacy_id)
    return [
        to_order_out(order, name, pharmacy) for order, name, pharmacy in await db.execute(query)
    ]


async def answer_order(
    db: AsyncSession, pharmacy: Pharmacy, order_id: UUID, status: OrderStatus
) -> None:
    order = await db.get(PharmacyOrder, order_id, with_for_update=True)
    if order is None or order.pharmacy_id != pharmacy.id:
        raise NotFound("We could not find that request.")
    if order.status is not OrderStatus.ASKED:
        raise Conflict("This request was already answered or cancelled.")
    order.status = status
    is_ready = status is OrderStatus.READY
    await notify(
        db,
        order.patient_id,
        "Your medicines are ready" if is_ready else "They do not have it",
        f"{pharmacy.name}, {pharmacy.phone}" if is_ready else f"{pharmacy.name}. Try another one.",
        "/pharmacy",
    )
    await db.commit()


async def close_order(
    db: AsyncSession, patient_id: UUID, order_id: UUID, status: OrderStatus
) -> None:
    """Collecting adds the tablets to the patient's own count, so nobody types it again."""
    order = await db.get(PharmacyOrder, order_id, with_for_update=True)
    if order is None or order.patient_id != patient_id:
        raise NotFound("We could not find that request.")
    allowed_from = {
        OrderStatus.CANCELLED: {OrderStatus.ASKED, OrderStatus.READY},
        OrderStatus.COLLECTED: {OrderStatus.READY},
    }[status]
    if order.status not in allowed_from:
        raise Conflict("This request is already closed.")
    order.status = status
    if status is OrderStatus.COLLECTED:
        for line in order.lines:
            medicine = await db.get(Medicine, UUID(line["medicine_id"]), with_for_update=True)
            if medicine and medicine.patient_id == patient_id:
                medicine.stock = (medicine.stock or 0) + line["tablets"]
                medicine.refill_reminder_sent = False
    await db.commit()


async def remind_about_refills(db: AsyncSession, now: datetime) -> None:
    """One message when a medicine is about to run out, before the strip is empty."""
    rows = await db.scalars(
        select(Medicine).where(
            Medicine.stopped_at.is_(None),
            Medicine.stock.is_not(None),
            Medicine.refill_reminder_sent.is_(False),
        )
    )
    running_low: dict[UUID, list[str]] = defaultdict(list)
    for medicine in rows.all():
        days_left = schedule.days_of_stock_left(medicine)
        if days_left is None or days_left > medicines.LOW_STOCK_DAYS:
            continue
        needed_until = medicine.ends_on or now.date() + timedelta(days=365)
        if needed_until <= now.date() + timedelta(days=days_left):
            continue
        medicine.refill_reminder_sent = True
        running_low[medicine.patient_id].append(f"{medicine.name}: about {days_left} days left")
    for patient_id, lines in running_low.items():
        await notify(db, patient_id, "Buy soon", ", ".join(lines), "/pharmacy")
