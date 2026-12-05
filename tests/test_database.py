"""Tests for database initialization, schema inspection, execution, and empty results."""

from __future__ import annotations

import pytest
from sqlalchemy import text

from core.query_executor import QueryExecutor
from core.sql_validator import SQLValidator
from database.db_manager import DatabaseManager, QueryHistoryStore
from database.schema_inspector import SchemaInspector


def test_database_initialization(db_manager: DatabaseManager, schema_inspector: SchemaInspector):
    ok, msg = db_manager.test_connection()
    assert ok is True
    assert "SQLite" in msg

    tables = schema_inspector.get_table_names()
    assert tables == ["customers", "order_items", "orders", "payments", "products"]
    assert schema_inspector.get_total_records() > 100


def test_schema_inspection(schema_inspector: SchemaInspector):
    orders_schema = schema_inspector.get_table_schema("orders")
    col_names = [c.name for c in orders_schema.columns]
    assert col_names == ["order_id", "customer_id", "order_date", "status", "total_amount"]
    assert orders_schema.primary_keys == ["order_id"]
    assert any(
        fk["column"] == "customer_id" and fk["referred_table"] == "customers"
        for fk in orders_schema.foreign_keys
    )

    rels = schema_inspector.get_relationships()
    assert len(rels) >= 4

    sample_df = schema_inspector.get_sample_rows("customers", limit=5)
    assert len(sample_df) == 5

    prompt_text = schema_inspector.get_schema_prompt_text()
    assert "customers" in prompt_text
    assert "Jaipur" in prompt_text


def test_read_only_enforcement_at_driver_level(db_manager: DatabaseManager):
    engine = db_manager.get_read_only_engine()
    with pytest.raises(Exception):
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM customers WHERE customer_id = 1"))


def test_valid_sql_execution_and_jaipur_customers(
    db_manager: DatabaseManager, schema_inspector: SchemaInspector
):
    validator = SQLValidator(schema_inspector.get_valid_tables_and_columns())
    executor = QueryExecutor(db_manager=db_manager, validator=validator)

    result = executor.execute("SELECT customer_id, name, city FROM customers WHERE LOWER(city) = 'jaipur'")
    assert result.success is True
    assert result.is_empty is False
    assert result.row_count >= 4
    assert all(city == "Jaipur" for city in result.df["city"].tolist())


def test_empty_result_handling(
    db_manager: DatabaseManager, schema_inspector: SchemaInspector
):
    validator = SQLValidator(schema_inspector.get_valid_tables_and_columns())
    executor = QueryExecutor(db_manager=db_manager, validator=validator)

    result = executor.execute("SELECT * FROM customers WHERE city = 'Atlantis'")
    assert result.success is True
    assert result.is_empty is True
    assert result.row_count == 0
    assert result.df.empty


def test_query_history_store(history_store: QueryHistoryStore):
    rec_id = history_store.add_record(
        original_question="Who is the best customer?",
        clarification_question="How would you like to define the best/top customer?",
        clarification_selection="Highest total spending",
        resolved_intent="Find the customer with the highest total spending.",
        generated_sql="SELECT * FROM customers LIMIT 1",
        execution_status="success",
        row_count=1,
        execution_duration_ms=4.5,
    )
    assert rec_id > 0
    stats = history_store.get_stats()
    assert stats["total_queries"] == 1
    assert stats["successful_queries"] == 1
    assert stats["failed_queries"] == 0
    records = history_store.list_records()
    assert records[0]["clarification_selection"] == "Highest total spending"
