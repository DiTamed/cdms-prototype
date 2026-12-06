import pandas as pd

REQUIRED_COLUMNS = {"productId"}

def read_products_excel(file_obj) -> list[dict]:
    frame = pd.read_excel(file_obj, engine="openpyxl")
    missing = REQUIRED_COLUMNS - set(frame.columns)
    if missing:
        raise ValueError(f"Missing required Excel columns: {', '.join(sorted(missing))}")
    frame = frame.where(pd.notna(frame), None)
    products = []
    for record in frame.to_dict(orient="records"):
        try:
            product_id = int(record["productId"])
            if isinstance(record["productId"], float) and not record["productId"].is_integer():
                continue
            record["productId"] = product_id
            products.append(record)
        except (TypeError, ValueError, OverflowError):
            continue
    return products
