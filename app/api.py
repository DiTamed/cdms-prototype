import json
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session
from app.database import get_db
from app.services.change_detector import ingest_many
from app.services.excel import read_products_excel
from app.services.webhook import process_inventory_webhook
from app.models import Product, ChangeEvent
from sqlalchemy import select, desc

router = APIRouter()

@router.get("/health")
def health():
    return {"status": "ok"}

@router.post("/ingest/products")
def ingest_products(payload: list[dict], db: Session = Depends(get_db)):
    if not payload:
        return {"received": 0, "inserted": 0, "updated": 0, "unchanged": 0}
    if any("productId" not in p for p in payload):
        raise HTTPException(422, "Each product must contain productId")
    return ingest_many(db, payload, "rest")

@router.post("/imports/excel")
def import_excel(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename.lower().endswith((".xlsx", ".xls")):
        raise HTTPException(400, "Only .xlsx/.xls files are supported")
    try:
        products = read_products_excel(file.file)
        return ingest_many(db, products, "excel")
    except ValueError as exc:
        raise HTTPException(422, str(exc))

@router.post("/webhooks/inventory")
async def inventory_webhook(request: Request, db: Session = Depends(get_db)):
    try:
        body = await request.json()
        if not isinstance(body, dict):
            raise ValueError("Webhook payload must be a JSON object")
        return process_inventory_webhook(db, body)
    except (ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(400, str(exc))

@router.get("/products")
def list_products(skip: int = 0, limit: int = 50, db: Session = Depends(get_db)):
    rows = db.scalars(select(Product).order_by(Product.source_product_id).offset(skip).limit(min(limit, 200))).all()
    return [{"productId": p.source_product_id, "sku": p.sku, "partnerSKU": p.partner_sku,
             "productName": p.product_name, "contentHash": p.content_hash, "payload": p.payload} for p in rows]

@router.get("/changes")
def list_changes(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    rows = db.scalars(select(ChangeEvent).order_by(desc(ChangeEvent.created_at)).offset(skip).limit(min(limit, 500))).all()
    return [{"id": e.id, "productId": e.source_product_id, "type": e.change_type,
             "hash": e.content_hash, "source": e.source, "createdAt": e.created_at} for e in rows]
