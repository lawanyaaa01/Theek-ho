"""How pharmacies send us their stock: a file, or straight from their billing software.

Nothing is asked of a pharmacy while a patient searches. Stock is copied here in batches, so a
search reads only our own table and stays fast, however many pharmacies join.
"""

import csv
import io
import re
from collections.abc import Iterable, Sequence
from itertools import batched
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select, tuple_, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session_factory
from app.errors import FileRejected, NotFound, ServiceUnavailable
from app.models import ImportStatus, Pharmacy, PharmacyStock, Product, StockImport, User, utc_now
from app.schemas import PharmacyIn, StockItemOut, StockLine
from app.services import catalog, queue, storage
from app.services.security import hash_secret, new_secret

IMPORT_JOB = "import_stock"
BATCH_SIZE = 1000
MAX_ROWS = 50_000
COLUMNS = {"name", "strength", "quantity", "price"}


def simplify_strength(strength: str) -> str:
    return re.sub(r"\s+", "", strength.lower())


def match_key(name: str, strength: str) -> str:
    """Same ingredient and strength gives the same key, so any brand of it is found."""
    ingredient = catalog.find_medicine_key(name) or catalog.simplify(name)
    return f"{ingredient}|{simplify_strength(strength)}"


async def get_own_pharmacy(db: AsyncSession, owner_id: UUID) -> Pharmacy:
    pharmacy = await db.scalar(select(Pharmacy).where(Pharmacy.owner_id == owner_id))
    if pharmacy is None:
        raise NotFound("Add your pharmacy first.")
    return pharmacy


async def save_own_pharmacy(db: AsyncSession, owner: User, request: PharmacyIn) -> Pharmacy:
    pharmacy = await db.scalar(select(Pharmacy).where(Pharmacy.owner_id == owner.id))
    if pharmacy is None:
        pharmacy = Pharmacy(owner_id=owner.id)
        db.add(pharmacy)
    for field, value in request.model_dump().items():
        setattr(pharmacy, field, value)
    await db.commit()
    return pharmacy


async def make_api_key(db: AsyncSession, pharmacy: Pharmacy) -> str:
    """Shown once. Making a new key switches the old one off."""
    api_key = new_secret()
    pharmacy.api_key_hash = hash_secret(api_key)
    await db.commit()
    return api_key


async def find_by_api_key(db: AsyncSession, api_key: str) -> Pharmacy | None:
    return await db.scalar(select(Pharmacy).where(Pharmacy.api_key_hash == hash_secret(api_key)))


def keep_last_of_each(lines: Iterable[StockLine]) -> dict[tuple[str, str], StockLine]:
    """One row per product. A file that repeats a product keeps the last line."""
    return {(line.name, line.strength): line for line in lines}


async def save_lines(db: AsyncSession, pharmacy_id: UUID, lines: Iterable[StockLine]) -> int:
    """Adds or updates in batches. Sending the same lines again changes nothing."""
    unique_lines = keep_last_of_each(lines)
    for batch in batched(unique_lines.items(), BATCH_SIZE):
        by_product = dict(batch)
        await db.execute(
            insert(Product)
            .values(
                [
                    {"name": name, "strength": strength, "match_key": match_key(name, strength)}
                    for name, strength in sorted(by_product)
                ]
            )
            .on_conflict_do_nothing(index_elements=["name", "strength"])
        )
        products = await db.execute(
            select(Product.id, Product.name, Product.strength).where(
                tuple_(Product.name, Product.strength).in_(list(by_product))
            )
        )
        rows = [
            {
                "product_id": product_id,
                "pharmacy_id": pharmacy_id,
                "quantity": by_product[(name, strength)].quantity,
                "price_paise": round(by_product[(name, strength)].price_rupees * 100),
                "updated_at": utc_now(),
            }
            for product_id, name, strength in products
        ]
        statement = insert(PharmacyStock).values(sorted(rows, key=lambda row: row["product_id"]))
        await db.execute(
            statement.on_conflict_do_update(
                index_elements=["product_id", "pharmacy_id"],
                set_={
                    "quantity": statement.excluded.quantity,
                    "price_paise": statement.excluded.price_paise,
                    "updated_at": statement.excluded.updated_at,
                },
            )
        )
        await db.commit()
    return len(unique_lines)


async def start_import(db: AsyncSession, pharmacy: Pharmacy, content: bytes) -> StockImport:
    if not content or len(content) > storage.max_upload_bytes():
        raise FileRejected("Please choose a CSV file that is not empty and not too big.")
    stock_import = StockImport(
        pharmacy_id=pharmacy.id,
        status=ImportStatus.WAITING,
        file_key=await storage.save_file("stock", pharmacy.id, content, "text/csv"),
    )
    db.add(stock_import)
    await db.commit()
    try:
        await queue.add_job(IMPORT_JOB, {"import_id": str(stock_import.id)})
    except ServiceUnavailable:
        stock_import.status = ImportStatus.FAILED
        stock_import.problem = "We could not start. Please send the file again."
        await db.commit()
    return stock_import


def read_csv(content: bytes) -> tuple[list[StockLine], int]:
    """Good rows are kept. Rows with a missing name or a bad number are counted and skipped."""
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise FileRejected("Save the file as CSV UTF-8 and send it again.") from error
    reader = csv.DictReader(io.StringIO(text))
    reader.fieldnames = [name.strip().lower() for name in reader.fieldnames or []]
    if missing := COLUMNS - set(reader.fieldnames):
        raise FileRejected(f"The first row needs these columns: {', '.join(sorted(missing))}.")
    lines, skipped = [], 0
    for row in reader:
        if len(lines) >= MAX_ROWS:
            raise FileRejected(f"The file has more than {MAX_ROWS} rows. Please split it.")
        try:
            lines.append(
                StockLine(
                    name=row["name"],
                    strength=row["strength"] or "",
                    quantity=row["quantity"],
                    price_rupees=row["price"],
                )
            )
        except ValidationError:
            skipped += 1
    return lines, skipped


async def import_stock(payload: dict[str, str]) -> None:
    """Background job. A product missing from the new file is set to zero, not forgotten."""
    async with get_session_factory()() as db:
        stock_import = await db.get(StockImport, UUID(payload["import_id"]))
        if stock_import is None or stock_import.status is not ImportStatus.WAITING:
            return
        started_at = utc_now()
        try:
            lines, skipped = read_csv(await storage.load_file(stock_import.file_key))
            if not lines:
                raise FileRejected("We found no usable rows in this file.")
        except FileRejected as error:
            stock_import.status = ImportStatus.FAILED
            stock_import.problem = error.message
            await db.commit()
            return
        saved = await save_lines(db, stock_import.pharmacy_id, lines)
        await db.execute(
            update(PharmacyStock)
            .where(
                PharmacyStock.pharmacy_id == stock_import.pharmacy_id,
                PharmacyStock.updated_at < started_at,
            )
            .values(quantity=0, updated_at=utc_now())
        )
        stock_import.status = ImportStatus.DONE
        stock_import.rows_saved = saved
        stock_import.rows_skipped = skipped
        await db.commit()


async def list_imports(db: AsyncSession, pharmacy_id: UUID) -> Sequence[StockImport]:
    rows = await db.scalars(
        select(StockImport)
        .where(StockImport.pharmacy_id == pharmacy_id)
        .order_by(StockImport.created_at.desc())
        .limit(5)
    )
    return rows.all()


async def list_stock(db: AsyncSession, pharmacy_id: UUID, search: str) -> list[StockItemOut]:
    query = (
        select(PharmacyStock, Product)
        .join(Product, Product.id == PharmacyStock.product_id)
        .where(PharmacyStock.pharmacy_id == pharmacy_id)
        .order_by(Product.name, Product.strength)
        .limit(100)
    )
    if search:
        query = query.where(Product.name.icontains(search, autoescape=True))
    return [
        StockItemOut(
            name=product.name,
            strength=product.strength,
            quantity=stock.quantity,
            price_paise=stock.price_paise,
            updated_at=stock.updated_at,
        )
        for stock, product in await db.execute(query)
    ]
