from locust import HttpUser, task, between

class CDMSUser(HttpUser):
    wait_time = between(0.01, 0.1)

    @task(3)
    def health(self):
        self.client.get("/api/v1/health")

    @task(1)
    def list_products(self):
        self.client.get("/api/v1/products?limit=50")

    @task(2)
    def webhook_duplicate(self):
        event_id = "locust-duplicate-event"
        payload = {"id": event_id, "product": {"productId": 900001, "productName": "Spike load product"}}
        self.client.post("/api/v1/webhooks/inventory", json=payload)
