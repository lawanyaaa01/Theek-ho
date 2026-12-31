"""Made-up pharmacies for the demo. Real patients never see them."""

from datetime import time, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Pharmacy, PharmacyStock, utc_now
from app.schemas import StockLine
from app.services import stock

# Any fixed number. It stops two demos from making the same shops at the same moment.
LOCK_NUMBER = 72_190_284
REFRESH_AFTER = timedelta(hours=6)
HOME = (19.1197, 72.8468)

EVERYTHING = [
    StockLine(name="Glycomet", strength="500 mg", quantity=400, price_rupees=2.1),
    StockLine(name="Amlodipine", strength="5 mg", quantity=300, price_rupees=2.6),
    StockLine(name="Simvastatin", strength="20 mg", quantity=120, price_rupees=6.0),
    StockLine(name="Clopilet", strength="75 mg", quantity=150, price_rupees=7.5),
    StockLine(name="Pantocid", strength="40 mg", quantity=200, price_rupees=9.0),
    StockLine(name="Omez", strength="20 mg", quantity=200, price_rupees=5.5),
    StockLine(name="Warfarin", strength="3 mg", quantity=90, price_rupees=3.2),
    StockLine(name="Iron", strength="200 mg", quantity=90, price_rupees=1.8),
]
# Name, address, how far from the demo home in degrees, hours, delivers, stock.
SHOPS = [
    ("Corner Chemist (demo)", "2 Station Road", (0.0021, 0.0012), (9, 22), False, EVERYTHING[:1]),
    ("Sunflower Medical (demo)", "14 Lake Lane", (-0.0052, 0.0061), (8, 23), True, EVERYTHING),
    ("Banyan Pharmacy (demo)", "7 Market Street", (0.0093, -0.0048), (0, 0), False, EVERYTHING),
    ("Marigold Medicos (demo)", "31 Hill View", (-0.0151, -0.0102), (10, 21), True, EVERYTHING[:4]),
]


async def make_sure_they_exist(db: AsyncSession) -> None:
    """Safe to call for every demo. Old stock times are moved forward so they still count."""
    await db.execute(select(func.pg_advisory_xact_lock(LOCK_NUMBER)))
    known = list(
        await db.scalars(select(Pharmacy.id).where(Pharmacy.is_demo, Pharmacy.owner_id.is_(None)))
    )
    if known:
        await db.execute(
            update(PharmacyStock)
            .where(
                PharmacyStock.pharmacy_id.in_(known),
                PharmacyStock.updated_at < utc_now() - REFRESH_AFTER,
            )
            .values(updated_at=utc_now())
        )
        await db.commit()
        return
    shops = [
        (
            Pharmacy(
                name=name,
                address=f"{address}, Andheri East, Mumbai (made up)",
                phone="+91 00000 00000",
                pin_code="400069",
                latitude=HOME[0] + north,
                longitude=HOME[1] + east,
                opens_at=time(opens),
                closes_at=time(closes),
                delivers=delivers,
                is_demo=True,
            ),
            lines,
        )
        for name, address, (north, east), (opens, closes), delivers, lines in SHOPS
    ]
    db.add_all([shop for shop, _ in shops])
    await db.commit()
    for shop, lines in shops:
        await stock.save_lines(db, shop.id, lines)
