"""Natural Language Processing module for semantic question understanding."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Optional

from core.llm_provider import LLMError, LLMProvider


@dataclass
class NLPAnalysis:
    """Structured semantic breakdown of a user's natural-language question."""

    original_question: str
    entities: list[str] = field(default_factory=list)
    operations: list[str] = field(default_factory=list)
    filters: list[str] = field(default_factory=list)
    sorting: Optional[str] = None
    aggregations: list[str] = field(default_factory=list)
    time_expressions: list[str] = field(default_factory=list)
    referenced_tables: list[str] = field(default_factory=list)
    referenced_columns: list[str] = field(default_factory=list)
    intent_summary: str = ""
    source: str = "llm"


class NLPProcessor:
    """Extracts entities, operations, filters, aggregations, and schema references."""

    ENTITY_KEYWORDS: dict[str, str] = {
        "customer": "customers",
        "customers": "customers",
        "client": "customers",
        "buyer": "customers",
        "order": "orders",
        "orders": "orders",
        "purchase": "orders",
        "purchases": "orders",
        "product": "products",
        "products": "products",
        "item": "order_items",
        "items": "order_items",
        "stock": "products",
        "inventory": "products",
        "payment": "payments",
        "payments": "payments",
        "transaction": "payments",
    }

    COLUMN_SYNONYMS: dict[str, list[str]] = {
        "city": ["city", "location", "from"],
        "name": ["name", "who", "customer"],
        "total_amount": ["spending", "spend", "spent", "revenue", "amount", "sales", "value"],
        "order_date": ["date", "recent", "month", "year", "week", "day", "latest"],
        "status": ["status", "delivered", "shipped", "processing", "cancelled"],
        "category": ["category", "categories"],
        "price": ["price", "cost", "expensive", "cheapest"],
        "stock_quantity": ["stock", "inventory", "quantity"],
        "quantity": ["units", "sold", "quantity"],
        "payment_method": ["payment method", "upi", "credit card", "debit card", "net banking"],
        "payment_status": ["payment status", "refunded", "pending", "completed"],
    }

    def __init__(self, llm_provider: Optional[LLMProvider] = None) -> None:
        self.llm = llm_provider

    def analyze(
        self,
        question: str,
        schema_prompt_text: str,
        valid_schema: Optional[dict[str, set[str]]] = None,
    ) -> NLPAnalysis:
        """Analyze a natural-language question using the LLM, grounded with local extraction."""
        local = self.analyze_locally(question, valid_schema=valid_schema)
        if self.llm is None or not self.llm.is_configured():
            return local

        system_instruction = (
            "You are a senior database NLP analyzer. Extract semantic elements from the user's "
            "question strictly grounded in the provided database schema. Return JSON only."
        )
        prompt = f"""Analyze the following question against the database schema.

{schema_prompt_text}

User Question: "{question}"

Return a JSON object with these exact keys:
- "entities": list of business entities mentioned (e.g. ["customers", "orders"])
- "operations": list of query operations (e.g. ["select", "filter", "aggregate", "rank", "join", "sort"])
- "filters": list of explicit filter conditions mentioned (e.g. ["city = Jaipur"])
- "sorting": string describing sorting if implied (e.g. "DESC", "ASC") or null
- "aggregations": list of SQL aggregations needed (e.g. ["SUM", "COUNT", "AVG"])
- "time_expressions": list of time expressions in the question (e.g. ["recent", "last 30 days"])
- "referenced_tables": list of actual schema table names relevant to this question
- "referenced_columns": list of actual schema column names relevant to this question
- "intent_summary": concise one-sentence summary of what the user appears to be asking
"""
        try:
            data = self.llm.generate_json(
                prompt=prompt,
                system_instruction=system_instruction,
                temperature=0.0,
            )
            return NLPAnalysis(
                original_question=question,
                entities=self._ensure_str_list(data.get("entities")) or local.entities,
                operations=self._ensure_str_list(data.get("operations")) or local.operations,
                filters=self._ensure_str_list(data.get("filters")) or local.filters,
                sorting=data.get("sorting") if isinstance(data.get("sorting"), str) else local.sorting,
                aggregations=self._ensure_str_list(data.get("aggregations")) or local.aggregations,
                time_expressions=self._ensure_str_list(data.get("time_expressions")) or local.time_expressions,
                referenced_tables=self._filter_valid_tables(
                    self._ensure_str_list(data.get("referenced_tables")) or local.referenced_tables,
                    valid_schema,
                ),
                referenced_columns=self._ensure_str_list(data.get("referenced_columns")) or local.referenced_columns,
                intent_summary=str(data.get("intent_summary") or local.intent_summary),
                source="llm",
            )
        except LLMError:
            raise
        except Exception:
            return local

    def analyze_locally(
        self,
        question: str,
        valid_schema: Optional[dict[str, set[str]]] = None,
    ) -> NLPAnalysis:
        """Deterministic NLP feature extraction for offline analysis and test verification."""
        q_lower = question.lower().strip()
        tokens = re.findall(r"[a-zA-Z0-9_]+", q_lower)

        tables: list[str] = []
        for tok in tokens:
            mapped = self.ENTITY_KEYWORDS.get(tok)
            if mapped and mapped not in tables:
                tables.append(mapped)

        if valid_schema:
            for tbl in valid_schema:
                if tbl in q_lower and tbl not in tables:
                    tables.append(tbl)

        columns: list[str] = []
        for col, keywords in self.COLUMN_SYNONYMS.items():
            if any(kw in q_lower for kw in keywords):
                columns.append(col)

        operations: list[str] = ["select"]
        aggregations: list[str] = []
        if any(w in q_lower for w in ("total", "sum", "revenue", "spending", "spent")):
            aggregations.append("SUM")
            operations.append("aggregate")
        if any(w in q_lower for w in ("count", "how many", "number of", "most orders")):
            aggregations.append("COUNT")
            operations.append("aggregate")
        if any(w in q_lower for w in ("average", "avg", "mean")):
            aggregations.append("AVG")
            operations.append("aggregate")

        sorting: Optional[str] = None
        if any(w in q_lower for w in ("top", "best", "highest", "most", "latest", "recent", "desc")):
            sorting = "DESC"
            operations.append("sort")
        elif any(w in q_lower for w in ("lowest", "least", "cheapest", "oldest", "asc")):
            sorting = "ASC"
            operations.append("sort")

        filters: list[str] = []
        from_match = re.search(r"\bfrom\s+([A-Za-z][A-Za-z\s]{1,25}?)(?:$|\?|\.|,|\band\b|\bwith\b)", question, re.IGNORECASE)
        if from_match:
            val = from_match.group(1).strip()
            filters.append(f"city = '{val}'")
            operations.append("filter")

        for status_word in ("delivered", "shipped", "processing", "cancelled", "completed", "pending", "refunded"):
            if status_word in q_lower:
                filters.append(f"status = '{status_word.title()}'")
                if "filter" not in operations:
                    operations.append("filter")

        time_expressions: list[str] = []
        for expr in ("last 7 days", "last 30 days", "this month", "last month", "this year", "today", "yesterday", "recent", "latest", "lately"):
            if expr in q_lower:
                time_expressions.append(expr)

        return NLPAnalysis(
            original_question=question,
            entities=list(tables),
            operations=list(dict.fromkeys(operations)),
            filters=filters,
            sorting=sorting,
            aggregations=list(dict.fromkeys(aggregations)),
            time_expressions=time_expressions,
            referenced_tables=tables,
            referenced_columns=columns,
            intent_summary=f"Query regarding {', '.join(tables) if tables else 'database records'}",
            source="local",
        )

    @staticmethod
    def _ensure_str_list(val: Any) -> list[str]:
        if isinstance(val, list):
            return [str(x).strip() for x in val if str(x).strip()]
        return []

    @staticmethod
    def _filter_valid_tables(
        tables: list[str], valid_schema: Optional[dict[str, set[str]]]
    ) -> list[str]:
        if not valid_schema:
            return tables
        return [t for t in tables if t.lower() in valid_schema]
