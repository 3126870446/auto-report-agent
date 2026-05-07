"""初始化演示 SQLite 数据库，生成模拟订单数据。"""

import os
import random
import sqlite3
from datetime import date, timedelta

PRODUCTS = [
    "笔记本电脑", "手机", "平板电脑", "耳机", "键盘",
    "鼠标", "显示器", "音箱", "相机", "手表",
]

REGIONS = ["华北", "华南", "华东", "西部", "华中"]

# 各商品基础单价（用于生成模拟金额）
BASE_PRICES = {
    "笔记本电脑": 4999.0,
    "手机": 2999.0,
    "平板电脑": 1999.0,
    "耳机": 399.0,
    "键盘": 199.0,
    "鼠标": 99.0,
    "显示器": 1599.0,
    "音箱": 599.0,
    "相机": 3499.0,
    "手表": 1299.0,
}


def init_demo_db(db_path: str = "demo/demo.db") -> None:
    """创建（或重建）演示数据库，生成 30 天模拟订单数据。

    每天随机生成 20-50 笔订单，覆盖 10 种商品和 5 个区域。

    Args:
        db_path: SQLite 数据库文件路径。
    """
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)

    # 删除旧数据库，从头开始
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

    print(f"演示数据库已创建: {db_path}（共 {total_rows} 条记录）")


if __name__ == "__main__":
    init_demo_db()
