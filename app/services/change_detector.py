import hashlib
import json
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from app.models import Product, ChangeEvent

def canonical_json(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)

def payload_hash(payload: dict) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()

def ingest_product(db: Session, payload: dict, source: str = "polling") -> str:
    try:
        product_id = int(payload["productId"])
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Each product must contain a valid productId") from exc
    payload = dict(payload)
    payload["productId"] = product_id
    digest = payload_hash(payload)

    # Serialize concurrent updates for the same product, including first insert.
    # PostgreSQL advisory transaction lock prevents two workers racing on one ID.
    if db.bind and db.bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": product_id})

    current = db.scalar(select(Product).where(Product.source_product_id == product_id).with_for_update())
    if current is None:
        current = Product(
            source_product_id=product_id,
            sku=payload.get("sku"),
            partner_sku=payload.get("partnerSKU"),
            product_name=payload.get("productName"),
            content_hash=digest,
            payload=payload,
        )
        db.add(current)
        db.flush()
        db.add(ChangeEvent(source_product_id=product_id, change_type="NEW",
                           content_hash=digest, payload=payload, source=source))
        return "inserted"

    if current.content_hash == digest:
        return "unchanged"

    current.sku = payload.get("sku")
    current.partner_sku = payload.get("partnerSKU")
    current.product_name = payload.get("productName")
    current.content_hash = digest
    current.payload = payload
    db.add(ChangeEvent(source_product_id=product_id, change_type="UPDATED",
                       content_hash=digest, payload=payload, source=source))
    return "updated"

def ingest_many(db: Session, products: list[dict], source: str) -> dict:
    counts = {"received": len(products), "inserted": 0, "updated": 0, "unchanged": 0}
    try:
        for item in products:
            result = ingest_product(db, item, source)
            counts[result] += 1
        db.commit()
    except Exception:
        db.rollback()
        raise
    return counts


def detect_change(old_hash: str | None, new_hash: str) -> str:
    if old_hash is None:
        return "NEW"
    return "UNCHANGED" if old_hash == new_hash else "UPDATED"
