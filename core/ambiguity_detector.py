"""Ambiguity Detection Engine: identifies underspecified or multi-interpretation questions."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Optional

from core.llm_provider import LLMError, LLMProvider
from core.nlp_processor import NLPAnalysis


@dataclass
class ClarificationOption:
    """A single schema-grounded interpretation offered to the user."""

    label: str
    description: str
    resolved_intent: str


@dataclass
class AmbiguityResult:
    """Outcome of analyzing whether a user question requires clarification."""

    is_ambiguous: bool
    ambiguity_reasons: list[str] = field(default_factory=list)
    clarification_question: Optional[str] = None
    options: list[ClarificationOption] = field(default_factory=list)
    clear_intent: Optional[str] = None
    confidence: float = 0.9


class AmbiguityDetector:
    """Detects ambiguous adjectives, unclear time ranges, missing metrics, and entity ambiguity.

    Combines deterministic schema-grounded checks with Gemini semantic reasoning so that:
    - Unclear questions (e.g. 'Who is the best customer?') trigger crisp clarification options.
    - Unambiguous questions (e.g. 'Show all customers from Jaipur.') proceed straight to SQL.
    - Non-existent metrics/columns (e.g. profit when no cost/profit column exists) are never suggested.
    """

    AMBIGUOUS_EVAL_TERMS = (
        "best",
        "top",
        "worst",
        "biggest",
        "most valuable",
        "vip",
        "loyal",
        "performing",
        "popular",
        "leading",
        "highest",
    )

    EXPLICIT_METRIC_TERMS = (
        "spending",
        "spend",
        "spent",
        "revenue",
        "total_amount",
        "total amount",
        "most orders",
        "order count",
        "number of orders",
        "average order",
        "avg order",
        "aov",
        "units sold",
        "quantity",
        "price",
        "stock",
        "recent",
        "latest",
    )

    VAGUE_TIME_TERMS = ("recent", "recently", "lately", "latest", "new")
    EXPLICIT_TIME_TERMS = (
        "last 7 days",
        "past 7 days",
        "last 30 days",
        "past 30 days",
        "last week",
        "last month",
        "this month",
        "this year",
        "202",
        "top 5",
        "top 10",
        "latest 5",
        "latest 10",
        "last 5",
        "last 10",
    )

    # Terms indicating metrics not present in the e-commerce schema
    UNSUPPORTED_METRIC_PHRASES = ("profit", "margin", "net income", "roi", "discount")

    def __init__(self, llm_provider: Optional[LLMProvider] = None) -> None:
        self.llm = llm_provider

    def detect(
        self,
        question: str,
        schema_prompt_text: str,
        nlp_analysis: Optional[NLPAnalysis] = None,
        valid_schema: Optional[dict[str, set[str]]] = None,
    ) -> AmbiguityResult:
        """Analyze a question and decide if clarification is needed before SQL generation."""
        cleaned = question.strip()
        if not cleaned:
            return AmbiguityResult(
                is_ambiguous=True,
                ambiguity_reasons=["Empty question"],
                clarification_question="What would you like to query from the database?",
                options=[],
            )

        # First check deterministic high-precision rules (also protects against LLM over/under-triggering)
        rule_result = self._detect_by_rules(cleaned, valid_schema=valid_schema)

        if self.llm is not None and self.llm.is_configured():
            llm_result = self._detect_with_llm(
                cleaned,
                schema_prompt_text=schema_prompt_text,
                nlp_analysis=nlp_analysis,
                valid_schema=valid_schema,
            )
            # If the LLM flagged ambiguity with valid schema-grounded options, use it
            if llm_result.is_ambiguous and llm_result.options:
                return llm_result
            # If rule engine caught a classic underspecified pattern that LLM missed, enforce clarification
            if rule_result is not None and rule_result.is_ambiguous:
                return rule_result
            return llm_result

        if rule_result is not None:
            return rule_result

        # Default clear pass-through when no ambiguity triggers fired
        return AmbiguityResult(
            is_ambiguous=False,
            ambiguity_reasons=[],
            clear_intent=cleaned,
            confidence=0.85,
        )

    def _detect_with_llm(
        self,
        question: str,
        schema_prompt_text: str,
        nlp_analysis: Optional[NLPAnalysis],
        valid_schema: Optional[dict[str, set[str]]],
    ) -> AmbiguityResult:
        """Use the configured LLM provider to evaluate semantic ambiguity."""
        nlp_context = ""
        if nlp_analysis:
            nlp_context = (
                f"\nNLP Summary: entities={nlp_analysis.entities}, "
                f"operations={nlp_analysis.operations}, filters={nlp_analysis.filters}, "
                f"time_expressions={nlp_analysis.time_expressions}"
            )

        system_instruction = (
            "You are the Ambiguity Detection Engine for QuerySense, a Text-to-SQL system. "
            "Your job is to decide whether a natural-language question has multiple genuinely distinct "
            "SQL interpretations given ONLY the actual database schema. "
            "CRITICAL RULES:\n"
            "1. Do NOT ask unnecessary clarification questions when the user's intent is already clear "
            "(for example: 'Show all customers from Jaipur.', 'Count total orders by status.', 'List products under Electronics.').\n"
            "2. DO mark as ambiguous when the question uses vague qualifiers ('best', 'top', 'performing best', 'most valuable'), "
            "unclear time ranges ('recent orders' without days or row limit), missing ranking/aggregation metrics, or ambiguous entities.\n"
            "3. NEVER invent columns or business metrics that do not exist in the schema (for example, do NOT suggest 'profit' or 'margin' unless cost/profit columns exist in the schema).\n"
            "4. Return valid JSON only."
        )

        prompt = f"""Evaluate this question for ambiguity against the schema.

{schema_prompt_text}
{nlp_context}

User Question: "{question}"

Return JSON with exact keys:
{{
  "is_ambiguous": boolean,
  "ambiguity_reasons": ["short reason 1", ...],
  "clarification_question": "concise question for the user" or null,
  "options": [
    {{
      "label": "Short option title",
      "description": "Plain-English explanation grounded in actual schema columns",
      "resolved_intent": "Complete unambiguous instruction ready for SQL generation"
    }}
  ],
  "clear_intent": "Complete unambiguous intent if is_ambiguous is false, else null",
  "confidence": float between 0.0 and 1.0
}}
"""
        data = self.llm.generate_json(
            prompt=prompt,
            system_instruction=system_instruction,
            temperature=0.0,
        )

        is_ambiguous = bool(data.get("is_ambiguous", False))
        reasons = [str(r).strip() for r in (data.get("ambiguity_reasons") or []) if str(r).strip()]
        clar_q = data.get("clarification_question")
        clar_q_str = str(clar_q).strip() if clar_q else None

        raw_options = data.get("options") or []
        parsed_options: list[ClarificationOption] = []
        for opt in raw_options:
            if not isinstance(opt, dict):
                continue
            label = str(opt.get("label", "")).strip()
            desc = str(opt.get("description", "")).strip()
            resolved = str(opt.get("resolved_intent", "")).strip()
            if not label or not resolved:
                continue
            if self._mentions_unsupported_metric(f"{label} {desc} {resolved}", valid_schema):
                continue
            parsed_options.append(
                ClarificationOption(label=label, description=desc or label, resolved_intent=resolved)
            )

        if is_ambiguous and not parsed_options:
            # Fallback if LLM marked ambiguous without usable options
            is_ambiguous = False

        clear_intent = data.get("clear_intent")
        clear_intent_str = str(clear_intent).strip() if clear_intent else (None if is_ambiguous else question)

        try:
            confidence = float(data.get("confidence", 0.9))
        except (TypeError, ValueError):
            confidence = 0.9

        return AmbiguityResult(
            is_ambiguous=is_ambiguous,
            ambiguity_reasons=reasons,
            clarification_question=clar_q_str,
            options=parsed_options,
            clear_intent=clear_intent_str,
            confidence=confidence,
        )

    def _detect_by_rules(
        self,
        question: str,
        valid_schema: Optional[dict[str, set[str]]] = None,
    ) -> Optional[AmbiguityResult]:
        """High-precision deterministic ambiguity rules grounded in the e-commerce schema."""
        q_lower = question.lower()

        has_eval_term = any(re.search(rf"\b{re.escape(term)}\b", q_lower) for term in self.AMBIGUOUS_EVAL_TERMS)
        has_explicit_metric = any(term in q_lower for term in self.EXPLICIT_METRIC_TERMS)

        # Case 1: Customer ranking ambiguity ("Who is the best customer?", "Show me the top customers.")
        if ("customer" in q_lower or "customers" in q_lower or "buyer" in q_lower) and has_eval_term and not has_explicit_metric:
            return AmbiguityResult(
                is_ambiguous=True,
                ambiguity_reasons=[
                    "Ambiguous qualifier ('best'/'top') without a ranking metric",
                    "Multiple valid customer performance metrics exist in the schema",
                ],
                clarification_question="How would you like to define the best/top customer?",
                options=[
                    ClarificationOption(
                        label="Highest total spending",
                        description="Rank customers by sum of orders.total_amount.",
                        resolved_intent="Find the customer(s) with the highest total spending across orders (SUM of orders.total_amount).",
                    ),
                    ClarificationOption(
                        label="Most orders placed",
                        description="Rank customers by total number of orders placed.",
                        resolved_intent="Find the customer(s) who placed the highest number of orders (COUNT of orders.order_id).",
                    ),
                    ClarificationOption(
                        label="Most recent activity",
                        description="Rank customers by their latest order_date.",
                        resolved_intent="Find the customer(s) with the most recent order activity (MAX of orders.order_date).",
                    ),
                    ClarificationOption(
                        label="Highest average order value",
                        description="Rank customers by average spending per order.",
                        resolved_intent="Find the customer(s) with the highest average order value (AVG of orders.total_amount).",
                    ),
                ],
                confidence=0.95,
            )

        # Case 2: Product performance ambiguity ("Which product is performing best?", "Top products")
        if ("product" in q_lower or "products" in q_lower or "item" in q_lower) and has_eval_term and not has_explicit_metric:
            options = [
                ClarificationOption(
                    label="Highest total revenue",
                    description="Rank products by SUM(order_items.quantity * order_items.unit_price).",
                    resolved_intent="Find the product(s) generating the highest total revenue (SUM of order_items.quantity * order_items.unit_price).",
                ),
                ClarificationOption(
                    label="Highest units sold",
                    description="Rank products by total quantity sold (SUM of order_items.quantity).",
                    resolved_intent="Find the product(s) with the highest total units sold (SUM of order_items.quantity).",
                ),
                ClarificationOption(
                    label="Most frequently ordered",
                    description="Rank products by number of distinct orders containing them.",
                    resolved_intent="Find the product(s) appearing in the highest number of orders (COUNT DISTINCT order_items.order_id).",
                ),
            ]
            # Only offer profit if profit/cost columns actually exist in schema
            if valid_schema and any("profit" in cols or "cost" in cols for cols in valid_schema.values()):
                options.append(
                    ClarificationOption(
                        label="Highest total profit",
                        description="Rank products by total profit margin.",
                        resolved_intent="Find the product(s) with the highest total profit.",
                    )
                )
            return AmbiguityResult(
                is_ambiguous=True,
                ambiguity_reasons=[
                    "Ambiguous performance metric ('best'/'top'/'performing')",
                    "Schema supports revenue, units sold, and order frequency",
                ],
                clarification_question="Which metric should measure product performance?",
                options=options,
                confidence=0.94,
            )

        # Case 3: Unclear time range ("Show recent orders.", "Show latest payments.")
        has_vague_time = any(re.search(rf"\b{re.escape(term)}\b", q_lower) for term in self.VAGUE_TIME_TERMS)
        has_explicit_time = any(term in q_lower for term in self.EXPLICIT_TIME_TERMS) or bool(
            re.search(r"\b(?:last|past)\s+\d+\s+(?:day|days|week|weeks|month|months|order|orders)\b", q_lower)
        )
        if has_vague_time and not has_explicit_time:
            entity = "payments" if "payment" in q_lower else "orders"
            date_col = "payment_date" if entity == "payments" else "order_date"
            return AmbiguityResult(
                is_ambiguous=True,
                ambiguity_reasons=[
                    "Unclear time range ('recent'/'latest') with no day window or row limit specified",
                ],
                clarification_question=f"What time range or limit should be used for recent {entity}?",
                options=[
                    ClarificationOption(
                        label="Last 7 days",
                        description=f"Show {entity} placed within the last 7 days.",
                        resolved_intent=f"Show {entity} where {date_col} is within the last 7 days, ordered newest first.",
                    ),
                    ClarificationOption(
                        label="Last 30 days",
                        description=f"Show {entity} placed within the last 30 days.",
                        resolved_intent=f"Show {entity} where {date_col} is within the last 30 days, ordered newest first.",
                    ),
                    ClarificationOption(
                        label="Latest 10 records",
                        description=f"Show the 10 most recent {entity} ordered by {date_col}.",
                        resolved_intent=f"Show the latest 10 {entity} ordered by {date_col} descending.",
                    ),
                ],
                confidence=0.93,
            )

        # Case 4: Generic ambiguous category/city comparison ("Which city is best?", "Top categories")
        if ("city" in q_lower or "cities" in q_lower or "category" in q_lower or "categories" in q_lower) and has_eval_term and not has_explicit_metric:
            dimension = "city" if ("city" in q_lower or "cities" in q_lower) else "category"
            return AmbiguityResult(
                is_ambiguous=True,
                ambiguity_reasons=[
                    f"Ambiguous ranking metric for {dimension}",
                ],
                clarification_question=f"How should {dimension} performance be ranked?",
                options=[
                    ClarificationOption(
                        label="Highest total revenue",
                        description=f"Rank by total order revenue per {dimension}.",
                        resolved_intent=f"Rank each {dimension} by total revenue descending.",
                    ),
                    ClarificationOption(
                        label="Highest order / item count",
                        description=f"Rank by total volume per {dimension}.",
                        resolved_intent=f"Rank each {dimension} by total order count descending.",
                    ),
                ],
                confidence=0.9,
            )

        return None

    def _mentions_unsupported_metric(
        self, text: str, valid_schema: Optional[dict[str, set[str]]]
    ) -> bool:
        lower = text.lower()
        all_cols = set()
        if valid_schema:
            for cols in valid_schema.values():
                all_cols.update(cols)
        for phrase in self.UNSUPPORTED_METRIC_PHRASES:
            if phrase in lower and phrase not in all_cols:
                return True
        return False
