"""Clarification Engine: manages multi-turn ambiguity resolution and intent synthesis."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from core.ambiguity_detector import AmbiguityResult, ClarificationOption
from core.llm_provider import LLMError, LLMProvider


@dataclass
class ClarificationContext:
    """Tracks original question, detected ambiguity, and confirmed user resolution."""

    original_question: str
    clarification_question: str
    options: list[ClarificationOption]
    selected_option: Optional[ClarificationOption] = None
    custom_clarification: Optional[str] = None
    resolved_intent: Optional[str] = None
    is_resolved: bool = False


class ClarificationEngine:
    """Presents clarification choices and synthesizes final confirmed query intent."""

    def __init__(self, llm_provider: Optional[LLMProvider] = None) -> None:
        self.llm = llm_provider

    def create_context(
        self, original_question: str, ambiguity_result: AmbiguityResult
    ) -> ClarificationContext:
        """Create a pending clarification context from an AmbiguityResult."""
        return ClarificationContext(
            original_question=original_question.strip(),
            clarification_question=(
                ambiguity_result.clarification_question
                or "Please clarify what you mean so I can generate accurate SQL:"
            ),
            options=list(ambiguity_result.options),
        )

    def resolve_with_option(
        self, context: ClarificationContext, option_index: int
    ) -> ClarificationContext:
        """Resolve clarification using one of the presented selectable options."""
        if option_index < 0 or option_index >= len(context.options):
            raise IndexError(f"Invalid clarification option index: {option_index}")

        chosen = context.options[option_index]
        context.selected_option = chosen
        context.custom_clarification = None
        context.resolved_intent = chosen.resolved_intent
        context.is_resolved = True
        return context

    def resolve_with_custom_text(
        self,
        context: ClarificationContext,
        custom_text: str,
        schema_prompt_text: str = "",
    ) -> ClarificationContext:
        """Resolve clarification by combining the original question with custom user input."""
        cleaned = custom_text.strip()
        if not cleaned:
            raise ValueError("Custom clarification text cannot be empty.")

        context.selected_option = None
        context.custom_clarification = cleaned
        context.resolved_intent = self._combine_intent(
            original_question=context.original_question,
            clarification_question=context.clarification_question,
            user_clarification=cleaned,
            schema_prompt_text=schema_prompt_text,
        )
        context.is_resolved = True
        return context

    def _combine_intent(
        self,
        original_question: str,
        clarification_question: str,
        user_clarification: str,
        schema_prompt_text: str = "",
    ) -> str:
        """Combine original question and custom clarification into an explicit intent."""
        if self.llm is not None and self.llm.is_configured():
            system_instruction = (
                "Combine the user's original question and their clarification into one clear, "
                "unambiguous analytical intent statement grounded in the schema. Return JSON only."
            )
            prompt = f"""{schema_prompt_text}

Original question: "{original_question}"
Clarification asked: "{clarification_question}"
User clarification: "{user_clarification}"

Return JSON: {{"resolved_intent": "..."}}
"""
            try:
                data = self.llm.generate_json(
                    prompt=prompt,
                    system_instruction=system_instruction,
                    temperature=0.0,
                )
                intent = str(data.get("resolved_intent", "")).strip()
                if intent:
                    return intent
            except LLMError:
                pass
            except Exception:
                pass

        return (
            f"Original question: '{original_question}'. "
            f"Clarified requirement: {user_clarification}."
        )
