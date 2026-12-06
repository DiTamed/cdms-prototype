import httpx
from app.config import settings

class InventoryClient:
    async def get_products_page(self, page_index: int, page_size: int):
        url = f"{settings.inventory_base_url.rstrip('/')}/api/v1/Products"
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(url, params={"PageIndex": page_index, "PageSize": page_size},
                                        timeout=30)
            if response.status_code >= 500:
                raise RuntimeError(f"Simulated inventory service failure: HTTP {response.status_code}")
            response.raise_for_status()
            body = response.json()
            return body["items"] if isinstance(body, dict) else body
