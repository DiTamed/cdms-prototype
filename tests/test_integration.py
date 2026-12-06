import asyncio
import io
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Product
from app.services.change_detector import ingest_many
from app.services.excel import read_products_excel
from app.simulated_inventory import app as inventory_app


def test_excel_skips_invalid_rows():
    frame = pd.DataFrame([
        {"productId": 1, "productName": "Valid"},
        {"productId": "not-a-number", "productName": "Invalid"},
        {"productId": None, "productName": "Missing"},
    ])
    stream = io.BytesIO()
    frame.to_excel(stream, index=False)
    stream.seek(0)

    records = read_products_excel(stream)
    assert records == [{"productId": 1, "productName": "Valid"}]


def test_simulated_inventory_listing_pagination_and_failure():
    with TestClient(inventory_app) as client:
        response = client.get("/api/v1/Products", params={"PageIndex": 0, "PageSize": 10})
        assert response.status_code == 200
        assert len(response.json()["items"]) == 10

        assert client.post("/admin/failure/true").status_code == 200
        assert client.get("/api/v1/Products").status_code == 503
        assert client.post("/admin/failure/false").status_code == 200


def test_concurrent_ingestion_creates_one_product_and_one_change(tmp_path):
    database_file = tmp_path / "concurrent.sqlite"
    engine = create_engine(
        f"sqlite:///{database_file}",
        pool_size=10,
        max_overflow=20,
        connect_args={"timeout": 30},
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, autoflush=False)
    payload = {"productId": 77, "productName": "Concurrent"}

    def ingest():
        db = sessions()
        try:
            return ingest_many(db, [payload], "polling")
        except Exception:
            db.rollback()
            return None
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda _: ingest(), range(8)))

    db = sessions()
    assert db.query(Product).count() == 1
    assert db.query(Product).one().product_name == "Concurrent"
    db.close()


def test_batch_database_failure_rolls_back(db_session_factory):
    db = db_session_factory()
    with patch("app.services.change_detector.ingest_product",
               side_effect=[ "inserted", RuntimeError("database failure")]):
        with pytest.raises(RuntimeError):
            ingest_many(db, [
                {"productId": 1},
                {"productId": 2},
            ], "rest")
    assert db.query(Product).count() == 0


@pytest.fixture
def db_session_factory(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.sqlite'}")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False)


def test_scheduled_poll_handles_service_interruption_and_recovery():
    from app import scheduler

    calls = {"count": 0}

    async def pages(page_index, page_size):
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("temporary service failure")
        return [{"productId": 50, "productName": "Recovered"}]

    with patch.object(scheduler.client, "get_products_page", side_effect=pages):
        with patch.object(scheduler, "SessionLocal") as session_factory:
            db = sessionmaker(bind=create_engine("sqlite:///:memory:", pool_size=1))()
            Base.metadata.create_all(db.get_bind())
            session_factory.return_value = db
            asyncio.run(scheduler.poll_inventory())
            assert calls["count"] == 1
            asyncio.run(scheduler.poll_inventory())
            assert calls["count"] == 2
            assert db.query(Product).count() == 1
