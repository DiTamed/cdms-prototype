
from pydantic import BaseModel, Field
from typing import Any

class ProductInput(BaseModel):
    productId: int
    sku: str | None = None
    partnerSKU: str | None = None
    productName: str | None = None
    assetType: str | None = None
    hasSerial: bool = False
    hasExpiration: bool = False
    color: str | None = None
    size: str | None = None
    description: str | None = None
    isActive: bool = True
    units: list[str] | None = None
    categories: list[dict[str, Any]] | None = None

class IngestResult(BaseModel):
    received: int
    inserted: int
    updated: int
    unchanged: int
