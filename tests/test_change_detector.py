import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import ChangeEvent, Product, ProcessedEvent
from app.services.change_detector import payload_hash, detect_change, ingest_many
from app.services.webhook import process_inventory_webhook

def test_hash_is_stable_for_key_order():
    assert payload_hash({"a": 1, "b": 2}) == payload_hash({"b": 2, "a": 1})

def test_same_payload_has_same_hash():
    data = {"productId": 1, "productName": "Phone"}
    assert detect_change(payload_hash(data), payload_hash(data)) == "UNCHANGED"

def test_modified_payload_has_different_hash():
    old = {"productId": 1, "productName": "Phone"}
    new = {"productId": 1, "productName": "Phone X"}
    assert detect_change(payload_hash(old), payload_hash(new)) == "UPDATED"

def test_first_seen_product_is_new():
    assert detect_change(None, payload_hash({"productId": 1})) == "NEW"


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False)()
    try:
        yield session
    finally:
        session.close()


def test_new_and_updated_and_unchanged(db):
    first = {"productId": 1, "productName": "Phone"}
    assert ingest_many(db, [first], "polling")["inserted"] == 1
    assert ingest_many(db, [first], "webhook")["unchanged"] == 1

    updated = {"productId": 1, "productName": "Phone X"}
    result = ingest_many(db, [updated], "excel")
    assert result["updated"] == 1
    assert db.query(ChangeEvent).count() == 2
    assert db.query(Product).one().product_name == "Phone X"


def test_duplicate_webhook_event_has_no_business_effect(db):
    body = {"id": "event-1", "event": "INVENTORY_CHANGED",
            "product": {"productId": 22, "productName": "Widget"}}
    assert process_inventory_webhook(db, body)["status"] == "accepted"
    assert process_inventory_webhook(db, body)["status"] == "duplicate"
    assert db.query(Product).count() == 1
    assert db.query(ChangeEvent).count() == 1
    assert db.query(ProcessedEvent).count() == 1


def test_invalid_product_id_rolls_back_batch(db):
    with pytest.raises(ValueError):
        ingest_many(db, [{"productId": "bad"}], "rest")
    assert db.query(Product).count() == 0
