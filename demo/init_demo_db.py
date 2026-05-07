"""Initialize a demo SQLite database with sample order data."""

import os
import random
import sqlite3
from datetime import date, timedelta

PRODUCTS = [
    "Laptop", "Phone", "Tablet", "Headphones", "Keyboard",
    "Mouse", "Monitor", "Speaker", "Camera", "Watch",
]

REGIONS = ["North", "South", "East", "West", "Central"]

# Base prices for each product (used to generate realistic amounts).
BASE_PRICES = {
    "Laptop": 4999.0,
    "Phone": 2999.0,
    "Tablet": 1999.0,
    "Headphones": 399.0,
    "Keyboard": 199.0,
    "Mouse": 99.0,
    "Monitor": 1599.0,
    "Speaker": 599.0,
    "Camera": 3499.0,
    "Watch": 1299.0,
}


def init_demo_db(db_path: str = "demo/demo.db") -> None:
    """Create (or recreate) the demo SQLite database with sample order data.

    Generates 30 days of random orders (today-30 to today) with 20-50 orders
    per day across 10 product types and 5 regions.

    Args:
        db_path: Path for the SQLite database file.
    """
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)

    # Remove existing DB so we start fresh.
    if os.path.exists(db_path):
        os.remove(db_path)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_date TEXT NOT NULL,
            product_name TEXT NOT NULL,
            region TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            amount REAL NOT NULL
        )
    """)

    today = date.today()
    start_date = today - timedelta(days=30)
    total_rows = 0

    current = start_date
    while current <= today:
        num_orders = random.randint(20, 50)
        date_str = current.strftime("%Y-%m-%d")

        rows = []
        for _ in range(num_orders):
            product = random.choice(PRODUCTS)
            region = random.choice(REGIONS)
            quantity = random.randint(1, 5)
            base_price = BASE_PRICES[product]
            amount = round(base_price * quantity * random.uniform(0.8, 1.2), 2)
            rows.append((date_str, product, region, quantity, amount))

        cursor.executemany(
            "INSERT INTO orders (order_date, product_name, region, quantity, amount) "
            "VALUES (?, ?, ?, ?, ?)",
            rows,
        )
        total_rows += num_orders
        current += timedelta(days=1)

    conn.commit()
    conn.close()

    print(f"Demo database created at '{db_path}' with {total_rows} rows.")


if __name__ == "__main__":
    init_demo_db()
