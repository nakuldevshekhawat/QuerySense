"""SQL Generation Engine: transforms confirmed intent into validated, dialect-aware SQL."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from core.llm_provider import LLMConfigurationError, LLMError, LLMProvider
from core.sql_validator import SQLValidator, ValidationResult


@dataclass
class SQLGenerationResult:
    """Structured output returned by the SQL Generation Engine."""

    sql: str
    explanation: str
    recommended_chart: str = "none"
    chart_x: Optional[str] = None
    chart_y: Optional[str] = None
    tables_used: list[str] = field(default_factory=list)
    dialect: str = "SQLite"
    validation: Optional[ValidationResult] = None


class SQLGenerator:
    """Generates read-only, schema-grounded SQL from confirmed natural-language intent."""

    def __init__(
        self,
        llm_provider: Optional[LLMProvider],
        validator: SQLValidator,
        dialect_label: str = "SQLite",
    ) -> None:
        self.llm = llm_provider
        self.validator = validator
        self.dialect_label = dialect_label

    def generate(
        self,
        confirmed_intent: str,
        schema_prompt_text: str,
        original_question: Optional[str] = None,
    ) -> SQLGenerationResult:
        """Generate and validate SQL for a confirmed analytical intent."""
        if self.llm is None or not self.llm.is_configured():
            raise LLMConfigurationError(
                "Gemini API key is not configured. Add GEMINI_API_KEY in .env to generate SQL from natural language."
            )

        system_instruction = (
            f"You are an expert {self.dialect_label} SQL architect for QuerySense. "
            "Generate a single, clean, read-only SELECT query strictly using tables and columns from the schema. "
            "RULES:\n"
            "1. Only use SELECT (never INSERT, UPDATE, DELETE, DROP, ALTER, PRAGMA, etc.).\n"
            "2. Never invent tables or columns that are not in the schema.\n"
            "3. Use explicit JOINs with clear aliases and handle NULL values safely (e.g., COALESCE where appropriate).\n"
            "4. Use case-insensitive string matching (LOWER(col) = LOWER('val')) when filtering text values like city or product names.\n"
            f"5. Write valid {self.dialect_label} syntax (for example, in SQLite use DATE('now', '-7 days') for recent date windows).\n"
            "6. Return valid JSON only."
        )

        orig_note = (
            f'Original User Question: "{original_question}"\n'
            if original_question and original_question != confirmed_intent
            else ""
        )

        prompt = f"""{schema_prompt_text}

{orig_note}Confirmed Intent: "{confirmed_intent}"

Return JSON with exact keys:
{{
  "sql": "Single valid {self.dialect_label} SELECT query",
  "explanation": "Simple, clear explanation of what the query does in 1-3 sentences",
  "recommended_chart": "bar" | "line" | "pie" | "none",
  "chart_x": "column name or alias for x-axis/category, or null",
  "chart_y": "numeric column name or alias for y-axis/values, or null"
}}
"""
        data = self.llm.generate_json(
            prompt=prompt,
            system_instruction=system_instruction,
            temperature=0.0,
        )

        raw_sql = str(data.get("sql", "")).strip()
        explanation = str(data.get("explanation", "")).strip() or "Executes the requested read-only query."
        rec_chart = str(data.get("recommended_chart", "none")).strip().lower()
        if rec_chart not in {"bar", "line", "pie", "none"}:
            rec_chart = "none"

        chart_x = data.get("chart_x")
        chart_y = data.get("chart_y")

        validation = self.validator.validate(raw_sql)

        # Single self-correction pass if LLM produced an invalid table/column or syntax error
        if not validation.is_valid:
            repaired_data = self._attempt_repair(
                raw_sql=raw_sql,
                errors=validation.errors,
                confirmed_intent=confirmed_intent,
                schema_prompt_text=schema_prompt_text,
                system_instruction=system_instruction,
            )
            if repaired_data is not None:
                raw_sql = str(repaired_data.get("sql", raw_sql)).strip()
                explanation = str(repaired_data.get("explanation", explanation)).strip() or explanation
                validation = self.validator.validate(raw_sql)

        final_sql = validation.sanitized_sql if validation.is_valid else raw_sql
        return SQLGenerationResult(
            sql=final_sql,
            explanation=explanation,
            recommended_chart=rec_chart,
            chart_x=str(chart_x) if chart_x else None,
            chart_y=str(chart_y) if chart_y else None,
            tables_used=validation.referenced_tables,
            dialect=self.dialect_label,
            validation=validation,
        )

    def _attempt_repair(
        self,
        raw_sql: str,
        errors: list[str],
        confirmed_intent: str,
        schema_prompt_text: str,
        system_instruction: str,
    ) -> Optional[dict]:
        """Give the LLM one chance to fix schema/syntax validation errors."""
        if self.llm is None:
            return None
        repair_prompt = f"""The SQL you generated failed validation. Fix it using ONLY valid schema tables/columns.

{schema_prompt_text}

Confirmed Intent: "{confirmed_intent}"
Invalid SQL:
{raw_sql}

Validation Errors:
{'; '.join(errors)}

Return corrected JSON with keys: "sql", "explanation", "recommended_chart", "chart_x", "chart_y".
"""
        try:
            return self.llm.generate_json(
                prompt=repair_prompt,
                system_instruction=system_instruction,
                temperature=0.0,
            )
        except LLMError:
            return None
        except Exception:
            return None
