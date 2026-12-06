from sqlalchemy.orm import Session
from app.models import ProcessedEvent
from app.services.change_detector import ingest_many

def process_inventory_webhook(db: Session, body: dict) -> dict:
    event_id = body.get("id")
    if not event_id:
        raise ValueError("Webhook event id is required")

    event_id = str(event_id)
    existing = db.get(ProcessedEvent, event_id)
    if existing:
        db.rollback()
        return {"status": "duplicate", "inserted": 0, "updated": 0, "unchanged": 0}

    try:
        db.add(ProcessedEvent(event_id=event_id, event_type=body.get("event", "unknown")))
        db.flush()
        product = body.get("product") or body.get("data")
        counts = {"received": 0, "inserted": 0, "updated": 0, "unchanged": 0}
        if isinstance(product, dict):
            counts = ingest_many(db, [product], "webhook")
        elif product is not None:
            db.rollback()
            raise ValueError("Webhook product/data field must be a JSON object")
        db.commit()
        return {"status": "accepted", **{key: counts[key] for key in ("inserted", "updated", "unchanged")}}
    except Exception as exc:
        db.rollback()
        existing = db.get(ProcessedEvent, event_id)
        if existing:
            return {"status": "duplicate", "inserted": 0, "updated": 0, "unchanged": 0}
        raise exc
