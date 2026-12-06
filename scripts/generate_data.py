import random
from faker import Faker
fake = Faker()

def generate(count=1000):
    for i in range(1, count + 1):
        yield {
            "productId": i,
            "sku": f"SKU-{i:06d}",
            "partnerSKU": f"PARTNER-{i:06d}",
            "productName": fake.catch_phrase(),
            "assetType": "Single",
            "hasSerial": random.choice([True, False]),
            "hasExpiration": random.choice([True, False]),
            "color": fake.color_name(),
            "size": random.choice(["S", "M", "L", "XL"]),
            "description": fake.text(max_nb_chars=100),
            "isActive": True,
            "units": ["PCS"],
            "categories": []
        }

if __name__ == "__main__":
    import json
    with open("sample_products.json", "w", encoding="utf-8") as f:
        json.dump(list(generate()), f, ensure_ascii=False, indent=2)
