"""Tests for AST-based SQL validation and destructive SQL rejection."""

from __future__ import annotations

import pytest

from core.sql_validator import SQLValidator
from database.schema_inspector import SchemaInspector


@pytest.fixture
def validator(schema_inspector: SchemaInspector) -> SQLValidator:
    return SQLValidator(
        valid_schema=schema_inspector.get_valid_tables_and_columns(),
        dialect="sqlite",
        max_rows=200,
    )


def test_valid_select_with_join_and_limit_enforcement(validator: SQLValidator):
    sql = """
    SELECT c.name, COUNT(o.order_id) AS order_count, SUM(o.total_amount) AS total_spent
    FROM customers c
    JOIN orders o ON c.customer_id = o.customer_id
    GROUP BY c.customer_id, c.name
    ORDER BY total_spent DESC
    """
    res = validator.validate(sql)
    assert res.is_valid is True
    assert res.applied_limit is True
    assert "LIMIT 200" in res.sanitized_sql.upper()
    assert set(res.referenced_tables) == {"customers", "orders"}


@pytest.mark.parametrize(
    "destructive_sql",
    [
        "DROP TABLE customers;",
        "DELETE FROM orders WHERE order_id = 1;",
        "INSERT INTO customers (customer_id, name, email, city, registration_date) VALUES (99, 'X', 'x@y.com', 'Delhi', '2025-01-01');",
        "UPDATE products SET price = 0;",
        "ALTER TABLE customers ADD COLUMN age INT;",
        "TRUNCATE TABLE payments;",
        "PRAGMA table_info(customers);",
        "SELECT * FROM customers; DROP TABLE orders;",
        "WITH cte AS (DELETE FROM orders RETURNING *) SELECT * FROM cte;",
    ],
)
def test_destructive_and_multi_statement_sql_rejected(
    validator: SQLValidator, destructive_sql: str
):
    res = validator.validate(destructive_sql)
    assert res.is_valid is False
    assert len(res.errors) >= 1


@pytest.mark.parametrize(
    "invalid_sql",
    [
        "",
        "SELECT * FROM nonexistent_table;",
        "SELECT profit_margin FROM products;",
        "SELECT c.fake_col FROM customers c;",
        "SELECT * FROM sqlite_master;",
        "SELECT FROM WHERE;",
    ],
)
def test_invalid_schema_and_syntax_rejected(validator: SQLValidator, invalid_sql: str):
    res = validator.validate(invalid_sql)
    assert res.is_valid is False
    assert len(res.errors) >= 1
