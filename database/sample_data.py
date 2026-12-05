"""Deterministic realistic e-commerce sample dataset and database initializer."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Optional
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import Session

from database.models import Base, Customer, Order, OrderItem, Payment, Product


def _enable_sqlite_fk(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def initialize_database(
    db_path: str | Path,
    force_recreate: bool = False,
    anchor_date: Optional[date] = None,
) -> Path:
    """Create and seed the e-commerce SQLite database deterministically.

    If the database already exists and contains all expected tables with rows,
    seeding is skipped unless ``force_recreate=True``.
    """
    target_path = Path(db_path).resolve()
    target_path.parent.mkdir(parents=True, exist_ok=True)

    if force_recreate and target_path.exists():
        target_path.unlink()

    engine = create_engine(f"sqlite:///{target_path}", future=True)
    event.listen(engine, "connect", _enable_sqlite_fk)

    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    expected_tables = {"customers", "orders", "products", "order_items", "payments"}

    if not force_recreate and expected_tables.issubset(existing_tables):
        with engine.connect() as conn:
            count = conn.execute(text("SELECT COUNT(*) FROM customers")).scalar_one()
            if count > 0:
                engine.dispose()
                return target_path

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    today = anchor_date or date.today()
    _seed_data(engine, today)
    engine.dispose()
    return target_path


def _seed_data(engine, today: date) -> None:
    """Populate deterministic, referentially intact e-commerce records.

    Designed intentionally so different business interpretations yield distinct winners:
    - Highest total spending: Vikram Malhotra (customer_id=2)
    - Most orders placed: Priya Nair (customer_id=3)
    - Most recent activity: Rohan Deshmukh (customer_id=4)
    - Highest average order value: Ananya Iyer (customer_id=5)
    - Highest product revenue: NovaBook Pro 15 (product_id=1)
    - Highest product units sold: AeroMouse Wireless (product_id=6)
    """
    customers_data = [
        (1, "Aarav Sharma", "aarav.sharma@example.com", "Jaipur", today - timedelta(days=420)),
        (2, "Vikram Malhotra", "vikram.malhotra@example.com", "Mumbai", today - timedelta(days=390)),
        (3, "Priya Nair", "priya.nair@example.com", "Bengaluru", today - timedelta(days=360)),
        (4, "Rohan Deshmukh", "rohan.deshmukh@example.com", "Pune", today - timedelta(days=310)),
        (5, "Ananya Iyer", "ananya.iyer@example.com", "Chennai", today - timedelta(days=280)),
        (6, "Meera Rathore", "meera.rathore@example.com", "Jaipur", today - timedelta(days=260)),
        (7, "Kabir Verma", "kabir.verma@example.com", "Delhi", today - timedelta(days=245)),
        (8, "Sneha Kulkarni", "sneha.kulkarni@example.com", "Pune", today - timedelta(days=230)),
        (9, "Aditya Joshi", "aditya.joshi@example.com", "Jaipur", today - timedelta(days=210)),
        (10, "Neha Kapoor", "neha.kapoor@example.com", "Delhi", today - timedelta(days=195)),
        (11, "Siddharth Rao", "siddharth.rao@example.com", "Hyderabad", today - timedelta(days=180)),
        (12, "Kavya Menon", "kavya.menon@example.com", "Bengaluru", today - timedelta(days=165)),
        (13, "Arjun Mehta", "arjun.mehta@example.com", "Mumbai", today - timedelta(days=150)),
        (14, "Ishita Bose", "ishita.bose@example.com", "Kolkata", today - timedelta(days=135)),
        (15, "Devansh Agarwal", "devansh.agarwal@example.com", "Jaipur", today - timedelta(days=120)),
        (16, "Tanvi Reddy", "tanvi.reddy@example.com", "Hyderabad", today - timedelta(days=105)),
        (17, "Nikhil Bansal", "nikhil.bansal@example.com", "Delhi", today - timedelta(days=90)),
        (18, "Riya Chatterjee", "riya.chatterjee@example.com", "Kolkata", today - timedelta(days=75)),
        (19, "Karan Singhania", "karan.singhania@example.com", "Mumbai", today - timedelta(days=50)),
        (20, "Pooja Saxena", "pooja.saxena@example.com", "Jaipur", today - timedelta(days=25)),
    ]

    products_data = [
        (1, "NovaBook Pro 15", "Electronics", 1450.00, 18),
        (2, "ZenTab Ultra 11", "Electronics", 680.00, 32),
        (3, "PixelView 27 Monitor", "Electronics", 420.00, 24),
        (4, "PulseWatch S4", "Wearables", 290.00, 45),
        (5, "FitBand Lite", "Wearables", 95.00, 85),
        (6, "AeroMouse Wireless", "Accessories", 45.00, 140),
        (7, "KeyCraft Mechanical Keyboard", "Accessories", 130.00, 52),
        (8, "USB-C Dock Hub", "Accessories", 85.00, 74),
        (9, "SoundCore ANC Headphones", "Audio", 240.00, 38),
        (10, "EchoBuds Studio", "Audio", 115.00, 64),
        (11, "ErgoChair Mesh Pro", "Home Office", 360.00, 15),
        (12, "LumiDesk LED Lamp", "Home Office", 65.00, 90),
        (13, "FlexStand Laptop Riser", "Home Office", 55.00, 110),
        (14, "VoltCharge 100W GaN", "Accessories", 60.00, 95),
        (15, "ClarityCam 4K Webcam", "Electronics", 160.00, 40),
    ]

    # Orders: (order_id, customer_id, days_ago, status, items=[(product_id, qty), ...], pay_method, pay_status)
    order_specs = [
        # Vikram Malhotra (id=2): highest total spend (3 large orders = 7630)
        (1, 2, 120, "Delivered", [(1, 2), (3, 1)], "Credit Card", "Completed"),
        (2, 2, 65, "Delivered", [(1, 2), (9, 2)], "Bank Transfer", "Completed"),
        (3, 2, 20, "Shipped", [(2, 1), (11, 1)], "Credit Card", "Completed"),
        # Priya Nair (id=3): most orders (7 smaller orders)
        (4, 3, 150, "Delivered", [(6, 2)], "UPI", "Completed"),
        (5, 3, 130, "Delivered", [(12, 1), (13, 1)], "UPI", "Completed"),
        (6, 3, 105, "Delivered", [(14, 1)], "Debit Card", "Completed"),
        (7, 3, 80, "Delivered", [(6, 3)], "UPI", "Completed"),
        (8, 3, 55, "Delivered", [(5, 1)], "UPI", "Completed"),
        (9, 3, 28, "Delivered", [(8, 1)], "Debit Card", "Completed"),
        (10, 3, 11, "Processing", [(6, 2)], "UPI", "Completed"),
        # Rohan Deshmukh (id=4): most recent activity (yesterday)
        (11, 4, 95, "Delivered", [(7, 1)], "Credit Card", "Completed"),
        (12, 4, 1, "Processing", [(4, 1), (6, 1)], "UPI", "Pending"),
        # Ananya Iyer (id=5): highest average order value (1 huge order = 4350)
        (13, 5, 48, "Delivered", [(1, 3)], "Bank Transfer", "Completed"),
        # Aarav Sharma (id=1, Jaipur)
        (14, 1, 110, "Delivered", [(2, 1), (7, 1)], "UPI", "Completed"),
        (15, 1, 40, "Delivered", [(9, 1), (6, 2)], "Credit Card", "Completed"),
        (16, 1, 4, "Shipped", [(15, 1)], "UPI", "Completed"),
        # Meera Rathore (id=6, Jaipur)
        (17, 6, 88, "Delivered", [(11, 1), (12, 1)], "Debit Card", "Completed"),
        (18, 6, 16, "Delivered", [(6, 4)], "UPI", "Completed"),
        # Kabir Verma (id=7, Delhi)
        (19, 7, 140, "Delivered", [(3, 1), (8, 1)], "Credit Card", "Completed"),
        (20, 7, 60, "Cancelled", [(1, 1)], "Credit Card", "Refunded"),
        (21, 7, 6, "Delivered", [(10, 2)], "UPI", "Completed"),
        # Sneha Kulkarni (id=8, Pune)
        (22, 8, 72, "Delivered", [(4, 1), (5, 2)], "Net Banking", "Completed"),
        (23, 8, 22, "Delivered", [(13, 2), (14, 1)], "UPI", "Completed"),
        # Aditya Joshi (id=9, Jaipur)
        (24, 9, 52, "Delivered", [(6, 5), (12, 2)], "Debit Card", "Completed"),
        (25, 9, 9, "Delivered", [(2, 1)], "Credit Card", "Completed"),
        # Neha Kapoor (id=10, Delhi)
        (26, 10, 115, "Delivered", [(9, 1)], "Credit Card", "Completed"),
        (27, 10, 34, "Delivered", [(6, 3), (8, 1)], "UPI", "Completed"),
        # Siddharth Rao (id=11, Hyderabad)
        (28, 11, 92, "Delivered", [(1, 1), (6, 2)], "Bank Transfer", "Completed"),
        (29, 11, 14, "Shipped", [(7, 1), (15, 1)], "Credit Card", "Completed"),
        # Kavya Menon (id=12, Bengaluru)
        (30, 12, 68, "Delivered", [(4, 2)], "UPI", "Completed"),
        (31, 12, 3, "Processing", [(10, 1), (14, 2)], "UPI", "Pending"),
        # Arjun Mehta (id=13, Mumbai)
        (32, 13, 85, "Delivered", [(3, 2)], "Credit Card", "Completed"),
        (33, 13, 26, "Cancelled", [(11, 1)], "Debit Card", "Refunded"),
        # Ishita Bose (id=14, Kolkata)
        (34, 14, 45, "Delivered", [(5, 2), (6, 4)], "UPI", "Completed"),
        (35, 14, 5, "Delivered", [(12, 2), (13, 1)], "Net Banking", "Completed"),
        # Devansh Agarwal (id=15, Jaipur)
        (36, 15, 38, "Delivered", [(7, 2), (6, 2)], "Debit Card", "Completed"),
        # Tanvi Reddy (id=16, Hyderabad)
        (37, 16, 29, "Delivered", [(2, 1), (10, 1)], "Credit Card", "Completed"),
        # Nikhil Bansal (id=17, Delhi)
        (38, 17, 19, "Delivered", [(9, 1), (14, 1)], "UPI", "Completed"),
        # Riya Chatterjee (id=18, Kolkata)
        (39, 18, 12, "Shipped", [(4, 1), (6, 3)], "Credit Card", "Completed"),
        # Karan Singhania (id=19, Mumbai)
        (40, 19, 8, "Delivered", [(3, 1), (15, 1)], "Net Banking", "Completed"),
        # Pooja Saxena (id=20, Jaipur)
        (41, 20, 2, "Processing", [(5, 1), (6, 2)], "UPI", "Pending"),
    ]

    price_by_product = {p[0]: p[3] for p in products_data}

    with Session(engine) as session:
        for cid, name, email, city, reg_date in customers_data:
            session.add(
                Customer(
                    customer_id=cid,
                    name=name,
                    email=email,
                    city=city,
                    registration_date=reg_date,
                )
            )

        for pid, pname, cat, price, stock in products_data:
            session.add(
                Product(
                    product_id=pid,
                    product_name=pname,
                    category=cat,
                    price=price,
                    stock_quantity=stock,
                )
            )

        session.flush()

        item_id_counter = 1
        for oid, cid, days_ago, status, items, pay_method, pay_status in order_specs:
            order_date = today - timedelta(days=days_ago)
            total_amount = round(sum(price_by_product[pid] * qty for pid, qty in items), 2)
            session.add(
                Order(
                    order_id=oid,
                    customer_id=cid,
                    order_date=order_date,
                    status=status,
                    total_amount=total_amount,
                )
            )
            session.flush()

            for pid, qty in items:
                session.add(
                    OrderItem(
                        item_id=item_id_counter,
                        order_id=oid,
                        product_id=pid,
                        quantity=qty,
                        unit_price=price_by_product[pid],
                    )
                )
                item_id_counter += 1

            session.add(
                Payment(
                    payment_id=oid,
                    order_id=oid,
                    payment_method=pay_method,
                    payment_status=pay_status,
                    payment_date=order_date,
                )
            )

        session.commit()


if __name__ == "__main__":
    from utils.config import get_config

    cfg = get_config()
    db_file = initialize_database(cfg.sqlite_db_path, force_recreate=True)
    print(f"Database initialized at: {db_file}")
