"""Generate the fictional CSV inputs used in this project."""

import csv
import random
from calendar import monthrange
from pathlib import Path


RAW_DIR = Path(__file__).resolve().parent / "raw"
STORES = [
    ("S01", "Alexandria Central", "Alexandria"),
    ("S02", "Cairo East", "Cairo"),
    ("S03", "Giza West", "Giza"),
    ("S04", "Mansoura Market", "Mansoura"),
]
PRODUCTS = [
    ("P01", "Ground Coffee", "Groceries", 138),
    ("P02", "Basmati Rice", "Groceries", 82),
    ("P03", "Olive Oil", "Groceries", 179),
    ("P04", "Pasta Pack", "Groceries", 39),
    ("P05", "Spray Cleaner", "Home Care", 72),
    ("P06", "Dish Soap", "Home Care", 58),
    ("P07", "Laundry Powder", "Home Care", 155),
    ("P08", "Paper Towels", "Home Care", 52),
    ("P09", "Shampoo", "Personal Care", 120),
    ("P10", "Hand Wash", "Personal Care", 61),
    ("P11", "Toothpaste", "Personal Care", 70),
    ("P12", "Body Lotion", "Personal Care", 143),
    ("P13", "Orange Juice", "Beverages", 44),
    ("P14", "Black Tea", "Beverages", 78),
    ("P15", "Sparkling Water", "Beverages", 19),
    ("P16", "Apple Juice", "Beverages", 42),
]


def write_csv(filename, columns, rows):
    with (RAW_DIR / filename).open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def main():
    rng = random.Random(42)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    write_csv("products.csv", ("product_id", "product_name", "category"),
              [product[:3] for product in PRODUCTS])
    write_csv("stores.csv", ("store_id", "store_name", "city"), STORES)

    sales = []
    order_number = 0
    orders_per_month = [58, 70, 74, 68, 83, 73, 81, 78, 92, 95, 107, 126]
    for month, order_count in enumerate(orders_per_month, start=1):
        for _ in range(order_count):
            order_number += 1
            order_id = f"O{order_number:04d}"
            day = rng.randint(1, monthrange(2025, month)[1])
            store_id = rng.choices(STORES, weights=(35, 30, 22, 13))[0][0]
            basket = rng.sample(PRODUCTS, rng.choices((1, 2, 3), weights=(25, 52, 23))[0])
            for line_number, (product_id, _, _, price) in enumerate(basket, start=1):
                quantity = rng.choices((1, 2, 3, 4), weights=(55, 30, 12, 3))[0]
                discount = rng.choices((0, 5, 10, 15), weights=(57, 20, 18, 5))[0]
                sales.append((f"{order_id}-{line_number}", order_id,
                              f"2025-{month:02d}-{day:02d}", store_id, product_id,
                              quantity, f"{price}.00", discount))

    # Input is deliberately untidy so the ETL has something concrete to clean.
    rng.shuffle(sales)
    for row_index in range(0, len(sales), 173):
        line_id, order_id, date, store, product, quantity, price, discount = sales[row_index]
        sales[row_index] = (line_id, order_id, date, f" {store.lower()} ",
                            product.lower(), quantity, price, discount)
    sales.extend(sales[:7])
    sales.extend([
        ("BAD-1", "BAD", "2025-02-30", "S01", "P01", 1, "82.00", 0),
        ("BAD-2", "BAD", "2025-03-04", "S01", "P99", 1, "82.00", 0),
        ("BAD-3", "BAD", "2025-03-04", "S01", "P01", -1, "82.00", 0),
        ("BAD-4", "BAD", "2025-03-04", "S99", "P01", 1, "82.00", 0),
        ("BAD-5", "BAD", "2025-03-04", "S01", "P01", 1, "", 0),
        ("BAD-6", "BAD", "2025-03-04", "S01", "P01", 1, "82.00", 110),
    ])
    write_csv("sales.csv", ("line_id", "order_id", "sale_date", "store_id",
                            "product_id", "quantity", "unit_price", "discount_percent"), sales)


if __name__ == "__main__":
    main()
