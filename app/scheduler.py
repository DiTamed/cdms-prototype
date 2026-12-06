import asyncio
import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from app.config import settings
from app.database import SessionLocal
from app.services.vietful import InventoryClient
from app.services.change_detector import ingest_many

log = logging.getLogger(__name__)
client = InventoryClient()

async def poll_inventory():
    page = 0
    total = 0
    try:
        while True:
            items = await client.get_products_page(page, settings.inventory_page_size)
            if not items:
                break
            db = SessionLocal()
            try:
                ingest_many(db, items, "polling")
            finally:
                db.close()
            total += len(items)
            if len(items) < settings.inventory_page_size:
                break
            page += 1
        log.info("Inventory polling finished: %s products", total)
    except Exception:
        log.exception("Inventory polling failed; next scheduled run will retry")

def start_scheduler():
    scheduler = AsyncIOScheduler()
    scheduler.add_job(poll_inventory, "interval", seconds=settings.poll_interval_seconds,
                      id="inventory-product-poll", max_instances=1, coalesce=True)
    scheduler.start()
    return scheduler
