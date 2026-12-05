"""Tests for SQL generation, validation integration, and error handling."""

from __future__ import annotations

import pytest

from core.llm_provider import LLMConfigurationError, LLMRateLimitError
from core.query_executor import QueryExecutor
from core.sql_generator import SQLGenerator
from core.sql_validator import SQLValidator
from database.db_manager import DatabaseManager
from database.schema_inspector import SchemaInspector
from tests.conftest import StubLLMProvider


def test_sql_generation_and_execution_for_jaipur_customers(
    db_manager: DatabaseManager, schema_inspector: SchemaInspector
):
    validator = SQLValidator(schema_inspector.get_valid_tables_and_columns())
    stub = StubLLMProvider(
        responses={
            "jaipur": {
                "sql": "SELECT customer_id, name, email, city FROM customers WHERE LOWER(city) = 'jaipur' ORDER BY name",
                "explanation": "Retrieves all customers located in Jaipur sorted alphabetically.",
                "recommended_chart": "none",
                "chart_x": None,
                "chart_y": None,
            }
        }
    )

    generator = SQLGenerator(llm_provider=stub, validator=validator, dialect_label="SQLite")
    gen_res = generator.generate(
        confirmed_intent="Show all customers from Jaipur.",
        schema_prompt_text=schema_inspector.get_schema_prompt_text(),
    )

    assert gen_res.validation is not None
    assert gen_res.validation.is_valid is True
    assert "customers" in gen_res.tables_used

    executor = QueryExecutor(db_manager=db_manager, validator=validator)
    exec_res = executor.execute(gen_res.sql, chart_hint=gen_res.recommended_chart)
    assert exec_res.success is True
    assert exec_res.row_count >= 4
    assert all(c == "Jaipur" for c in exec_res.df["city"].tolist())


def test_sql_generation_missing_api_key_raises_config_error(
    schema_inspector: SchemaInspector,
):
    validator = SQLValidator(schema_inspector.get_valid_tables_and_columns())
    unconfigured_stub = StubLLMProvider(configured=False)
    generator = SQLGenerator(llm_provider=unconfigured_stub, validator=validator)

    with pytest.raises(LLMConfigurationError):
        generator.generate(
            confirmed_intent="Show all customers from Jaipur.",
            schema_prompt_text=schema_inspector.get_schema_prompt_text(),
        )


def test_sql_generation_propagates_rate_limit_error(schema_inspector: SchemaInspector):
    validator = SQLValidator(schema_inspector.get_valid_tables_and_columns())
    rate_limited_stub = StubLLMProvider(
        configured=True,
        raise_exc=LLMRateLimitError("Quota exhausted"),
    )
    generator = SQLGenerator(llm_provider=rate_limited_stub, validator=validator)

    with pytest.raises(LLMRateLimitError):
        generator.generate(
            confirmed_intent="Count total orders.",
            schema_prompt_text=schema_inspector.get_schema_prompt_text(),
        )
