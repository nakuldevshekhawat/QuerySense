"""Tests for NLP analysis, ambiguity detection, clear questions, and clarification flow."""

from __future__ import annotations

from core.ambiguity_detector import AmbiguityDetector
from core.clarification_engine import ClarificationEngine
from core.nlp_processor import NLPProcessor
from database.schema_inspector import SchemaInspector
from tests.conftest import StubLLMProvider


def test_ambiguous_best_customer_requires_clarification(schema_inspector: SchemaInspector):
    schema_prompt = schema_inspector.get_schema_prompt_text()
    valid_schema = schema_inspector.get_valid_tables_and_columns()

    detector = AmbiguityDetector(llm_provider=None)
    result = detector.detect(
        "Who is the best customer?",
        schema_prompt_text=schema_prompt,
        valid_schema=valid_schema,
    )

    assert result.is_ambiguous is True
    assert result.clarification_question is not None
    assert len(result.options) >= 3
    labels = [o.label.lower() for o in result.options]
    assert any("spending" in lbl for lbl in labels)
    assert any("orders" in lbl for lbl in labels)


def test_ambiguous_recent_orders_requires_clarification(schema_inspector: SchemaInspector):
    schema_prompt = schema_inspector.get_schema_prompt_text()
    valid_schema = schema_inspector.get_valid_tables_and_columns()

    detector = AmbiguityDetector(llm_provider=None)
    result = detector.detect(
        "Show recent orders.",
        schema_prompt_text=schema_prompt,
        valid_schema=valid_schema,
    )

    assert result.is_ambiguous is True
    labels = [o.label.lower() for o in result.options]
    assert any("7 days" in lbl for lbl in labels)
    assert any("30 days" in lbl for lbl in labels)


def test_ambiguous_product_performance_never_invents_profit(schema_inspector: SchemaInspector):
    schema_prompt = schema_inspector.get_schema_prompt_text()
    valid_schema = schema_inspector.get_valid_tables_and_columns()

    detector = AmbiguityDetector(llm_provider=None)
    result = detector.detect(
        "Which product is performing best?",
        schema_prompt_text=schema_prompt,
        valid_schema=valid_schema,
    )

    assert result.is_ambiguous is True
    all_text = " ".join(f"{o.label} {o.description}" for o in result.options).lower()
    assert "revenue" in all_text
    assert "units" in all_text
    assert "profit" not in all_text


def test_clear_question_jaipur_skips_clarification(schema_inspector: SchemaInspector):
    schema_prompt = schema_inspector.get_schema_prompt_text()
    valid_schema = schema_inspector.get_valid_tables_and_columns()

    # Stub LLM confirms clear intent
    stub = StubLLMProvider(
        responses={
            "jaipur": {
                "is_ambiguous": False,
                "ambiguity_reasons": [],
                "clarification_question": None,
                "options": [],
                "clear_intent": "Show all customers from Jaipur.",
                "confidence": 0.98,
            }
        }
    )

    nlp = NLPProcessor(llm_provider=stub)
    analysis = nlp.analyze_locally("Show all customers from Jaipur.", valid_schema=valid_schema)
    assert "customers" in analysis.referenced_tables
    assert any("Jaipur" in f for f in analysis.filters)

    detector = AmbiguityDetector(llm_provider=stub)
    result = detector.detect(
        "Show all customers from Jaipur.",
        schema_prompt_text=schema_prompt,
        nlp_analysis=analysis,
        valid_schema=valid_schema,
    )
    assert result.is_ambiguous is False
    assert result.clear_intent is not None


def test_clarification_flow_option_and_custom(schema_inspector: SchemaInspector):
    schema_prompt = schema_inspector.get_schema_prompt_text()
    valid_schema = schema_inspector.get_valid_tables_and_columns()

    detector = AmbiguityDetector(llm_provider=None)
    ambiguity = detector.detect(
        "Who is the best customer?",
        schema_prompt_text=schema_prompt,
        valid_schema=valid_schema,
    )
    engine = ClarificationEngine(llm_provider=None)
    ctx = engine.create_context("Who is the best customer?", ambiguity)

    resolved = engine.resolve_with_option(ctx, 0)
    assert resolved.is_resolved is True
    assert "spending" in (resolved.resolved_intent or "").lower()

    # Also test custom clarification combination
    ctx2 = engine.create_context("Who is the best customer?", ambiguity)
    resolved_custom = engine.resolve_with_custom_text(
        ctx2, "Customers from Jaipur with highest spending"
    )
    assert resolved_custom.is_resolved is True
    assert "Who is the best customer?" in (resolved_custom.resolved_intent or "")
    assert "Jaipur" in (resolved_custom.resolved_intent or "")
