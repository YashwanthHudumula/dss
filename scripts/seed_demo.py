"""
scripts/seed_demo.py
─────────────────────
Populates the database with realistic demo data:
  - 6 berths of varying sizes
  - 4 crane types
  - 8 vessels with near-future ETAs
  - 20 trucks with scheduled trips

Run:  python scripts/seed_demo.py
(from the backend/ directory with DATABASE_URL set)
"""
import asyncio
import sys
import os
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from port_dss.core.config import settings
from port_dss.models import (
    Base, Berth, CargoType, Crane, CraneType, Truck, Vessel, VesselStatus,
)

engine = create_async_engine(settings.DATABASE_URL, echo=False)
SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def seed():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with SessionLocal() as db:
        now = datetime.now(timezone.utc)

        # ── Berths ─────────────────────────────────────────────────────────────
        berths = [
            Berth(code="B01", name="Berth 1 – Container North",
                  length_meters=350, depth_meters=15, max_vessel_loa=340,
                  max_vessel_draft=14, supported_cargo=["container"], max_cranes=3,
                  latitude=1.2640, longitude=103.8180),
            Berth(code="B02", name="Berth 2 – Container South",
                  length_meters=300, depth_meters=14, max_vessel_loa=290,
                  max_vessel_draft=13, supported_cargo=["container", "ro_ro"], max_cranes=2,
                  latitude=1.2635, longitude=103.8185),
            Berth(code="B03", name="Berth 3 – Bulk East",
                  length_meters=250, depth_meters=12, max_vessel_loa=240,
                  max_vessel_draft=11, supported_cargo=["bulk_dry", "general"], max_cranes=2,
                  latitude=1.2628, longitude=103.8195),
            Berth(code="B04", name="Berth 4 – Bulk West",
                  length_meters=280, depth_meters=13, max_vessel_loa=270,
                  max_vessel_draft=12, supported_cargo=["bulk_liquid"], max_cranes=1,
                  latitude=1.2622, longitude=103.8200),
            Berth(code="B05", name="Berth 5 – Multi-purpose A",
                  length_meters=200, depth_meters=10, max_vessel_loa=195,
                  max_vessel_draft=9,  supported_cargo=["general", "ro_ro", "container"], max_cranes=2,
                  latitude=1.2618, longitude=103.8210),
            Berth(code="B06", name="Berth 6 – RoRo Terminal",
                  length_meters=180, depth_meters=9, max_vessel_loa=175,
                  max_vessel_draft=8,  supported_cargo=["ro_ro", "general"], max_cranes=1,
                  latitude=1.2612, longitude=103.8215),
        ]
        db.add_all(berths)
        await db.flush()

        # ── Cranes ─────────────────────────────────────────────────────────────
        cranes = [
            Crane(code="STS-01", name="STS Crane 1", crane_type="sts",
                  home_berth_id=berths[0].id, reachable_berths=[str(berths[0].id), str(berths[1].id)],
                  moves_per_hour=28),
            Crane(code="STS-02", name="STS Crane 2", crane_type="sts",
                  home_berth_id=berths[0].id, reachable_berths=[str(berths[0].id)],
                  moves_per_hour=30),
            Crane(code="STS-03", name="STS Crane 3", crane_type="sts",
                  home_berth_id=berths[1].id, reachable_berths=[str(berths[1].id)],
                  moves_per_hour=25),
            Crane(code="RTG-01", name="RTG Crane 1", crane_type="rtg",
                  home_berth_id=berths[2].id, reachable_berths=[str(berths[2].id), str(berths[3].id)],
                  moves_per_hour=20),
            Crane(code="RTG-02", name="RTG Crane 2", crane_type="rtg",
                  home_berth_id=berths[2].id, reachable_berths=[str(berths[2].id)],
                  moves_per_hour=22),
            Crane(code="MOB-01", name="Mobile Crane 1", crane_type="mobile",
                  home_berth_id=berths[4].id,
                  reachable_berths=[str(b.id) for b in berths],  # mobile = any berth
                  moves_per_hour=15),
        ]
        db.add_all(cranes)
        await db.flush()

        # ── Vessels ────────────────────────────────────────────────────────────
        vessels = [
            Vessel(imo_number="9321483", name="MV Pacific Star",
                   loa_meters=320, beam_meters=45, draft_meters=13,
                   cargo_type=CargoType.CONTAINER, teu_capacity=3000,
                   eta=now + timedelta(hours=4), status=VesselStatus.EXPECTED,
                   agent_name="Pacific Shipping Agents"),
            Vessel(imo_number="9456789", name="MV Atlantic Wind",
                   loa_meters=280, beam_meters=40, draft_meters=12,
                   cargo_type=CargoType.CONTAINER, teu_capacity=2000,
                   eta=now + timedelta(hours=7), status=VesselStatus.EXPECTED),
            Vessel(imo_number="9112233", name="MV Bulk Titan",
                   loa_meters=230, beam_meters=35, draft_meters=11,
                   cargo_type=CargoType.BULK_DRY, gross_tonnage=45000,
                   eta=now + timedelta(hours=2), status=VesselStatus.ANCHORED),
            Vessel(imo_number="9887766", name="MV LNG Pioneer",
                   loa_meters=260, beam_meters=38, draft_meters=12,
                   cargo_type=CargoType.BULK_LIQUID, gross_tonnage=60000,
                   eta=now + timedelta(hours=12), status=VesselStatus.EXPECTED),
            Vessel(imo_number="9234567", name="MV RoRo Express",
                   loa_meters=170, beam_meters=28, draft_meters=7,
                   cargo_type=CargoType.RO_RO,
                   eta=now + timedelta(hours=1), status=VesselStatus.ANCHORED),
            Vessel(imo_number="9345678", name="MV General Cargo I",
                   loa_meters=185, beam_meters=30, draft_meters=8,
                   cargo_type=CargoType.GENERAL,
                   eta=now + timedelta(hours=18), status=VesselStatus.EXPECTED),
            Vessel(imo_number="9456780", name="MV Horizon Trader",
                   loa_meters=295, beam_meters=42, draft_meters=13,
                   cargo_type=CargoType.CONTAINER, teu_capacity=2500,
                   eta=now + timedelta(hours=24), status=VesselStatus.EXPECTED),
            Vessel(imo_number="9567891", name="MV Southern Cross",
                   loa_meters=240, beam_meters=36, draft_meters=11,
                   cargo_type=CargoType.BULK_DRY, gross_tonnage=50000,
                   eta=now + timedelta(hours=30), status=VesselStatus.EXPECTED),
        ]
        db.add_all(vessels)
        await db.flush()

        # ── Trucks ─────────────────────────────────────────────────────────────
        carriers = ["FastFreight Ltd", "Ocean Haulage Co", "Port Logistics Inc", "Delta Transport"]
        trucks = []
        for i in range(1, 21):
            t = Truck(
                license_plate=f"SGP{1000+i}T",
                carrier_name=carriers[i % len(carriers)],
                driver_name=f"Driver {i}",
                rfid_tag=f"RFID{10000+i}",
            )
            trucks.append(t)
        db.add_all(trucks)
        await db.flush()

        await db.commit()
        print(f"✓ Seeded: {len(berths)} berths, {len(cranes)} cranes, "
              f"{len(vessels)} vessels, {len(trucks)} trucks")


if __name__ == "__main__":
    asyncio.run(seed())