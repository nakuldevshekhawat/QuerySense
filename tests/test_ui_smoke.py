"""Smoke tests verifying the FINNOVA-styled Streamlit app renders all 7 sections cleanly."""

from __future__ import annotations

from pathlib import Path
from streamlit.testing.v1 import AppTest

from core.gemini_client import GeminiClient
from ui.topbar import TOP_NAV_ITEMS

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


def test_streamlit_app_renders_all_sections_without_api_key(monkeypatch):
    monkeypatch.setattr(GeminiClient, "is_configured", lambda self: False)
    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.run()
    assert not at.exception, f"Initial AI Query Assistant render failed: {at.exception}"

    for section in TOP_NAV_ITEMS:
        btn = next(b for b in at.button if b.key == f"top_nav_{section}")
        btn.click().run()
        assert not at.exception, f"Section '{section}' raised exception: {at.exception}"

    settings_btn = next(b for b in at.button if b.key == "top_ic_settings")
    settings_btn.click().run()
    assert not at.exception, f"Settings section raised exception: {at.exception}"


def test_streamlit_chat_handles_ambiguous_question_without_crashing(monkeypatch):
    monkeypatch.setattr(GeminiClient, "is_configured", lambda self: False)
    at = AppTest.from_file(APP_PATH, default_timeout=15)
    at.run()
    assert not at.exception

    # Click quick prompt "Who is the best customer?"
    qp_btn = next(b for b in at.button if b.key == "purple_qp_0")
    qp_btn.click().run()
    assert not at.exception

    button_labels = [b.label for b in at.button]
    assert any("Highest total spending" in lbl for lbl in button_labels)
