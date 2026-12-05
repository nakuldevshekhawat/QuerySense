"""Settings page redesigned in FINNOVA visual system."""

from __future__ import annotations

import streamlit as st

from core.gemini_client import GeminiClient
from database.db_manager import DatabaseManager
from ui.styles import render_page_header
from utils.config import AppConfig, RECOMMENDED_FLASH_MODELS


def render_settings(
    config: AppConfig,
    db_manager: DatabaseManager,
    gemini_client: GeminiClient,
) -> None:
    """Render FINNOVA-styled Settings for AI provider, model config, and DB connection testing."""
    render_page_header(
        st,
        "Settings",
        "Manage AI provider configuration, Gemini Flash model selection, and database connectivity.",
        cta_label="+ AI Query Assistant",
        cta_target_page="AI Query Assistant",
    )

    is_ready = gemini_client.is_configured()
    db_ok, db_msg = db_manager.test_connection()
    db_info = config.get_database_display_info()

    with st.container(key="qs_dark_panel_settings"):
        left_col, right_col = st.columns([1.05, 1.75])

        with left_col:
            st.markdown(
                "<div style='font-size:1rem;font-weight:700;color:#F8FAFC;margin-bottom:0.55rem;'>System Modules</div>",
                unsafe_allow_html=True,
            )
            with st.container(key="qs_left_list_settings"):
                st.button(
                    f"AI Provider • {config.ai_provider}\nStatus: {config.masked_api_key()}  |  {gemini_client.model_name}",
                    key="set_card_ai",
                    type="primary",
                    use_container_width=True,
                )
                st.button(
                    f"Database • {db_info['backend']}\n{'Connected' if db_ok else 'Error'}  |  {db_info['mode']}",
                    key="set_card_db",
                    type="secondary",
                    use_container_width=True,
                )
                st.button(
                    f"QuerySense v{config.version}\nSQLite + PostgreSQL Abstraction Ready",
                    key="set_card_app",
                    type="secondary",
                    use_container_width=True,
                )

        with right_col:
            with st.container(key="qs_purple_detail_settings"):
                st.markdown(
                    f"""
                    <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:12px;">
                      <div>
                        <div style="font-size:0.74rem;opacity:0.84;">Configuration & Diagnostics</div>
                        <div style="font-size:1.32rem;font-weight:800;">{config.app_name} Settings <span class="qs-pill qs-pill-glass" style="margin-left:8px;">{'AI Ready' if is_ready else 'Setup Needed'}</span></div>
                      </div>
                      <div>
                        <div style="font-size:0.74rem;opacity:0.84;">API Key</div>
                        <div style="font-size:0.96rem;font-weight:700;">{config.masked_api_key()}</div>
                      </div>
                    </div>
                    <div class="qs-glass-grid">
                      <div class="qs-glass-card">
                        <div class="qs-glass-val" style="font-size:0.98rem;">{gemini_client.model_name}</div>
                        <div class="qs-glass-lbl">Active Gemini Flash model</div>
                      </div>
                      <div class="qs-glass-card">
                        <div class="qs-glass-val" style="font-size:0.98rem;">{db_info['backend']}</div>
                        <div class="qs-glass-lbl">{db_info['target']}</div>
                      </div>
                      <div class="qs-glass-card">
                        <div class="qs-glass-val">{config.max_query_rows} rows</div>
                        <div class="qs-glass-lbl">Safety limit enforced</div>
                      </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                available_models = st.session_state.get("discovered_flash_models") or list(
                    RECOMMENDED_FLASH_MODELS
                )
                if gemini_client.model_name not in available_models:
                    available_models = [gemini_client.model_name] + available_models

                selected_model = st.selectbox(
                    "Active Gemini Flash Model (Session)",
                    available_models,
                    index=available_models.index(gemini_client.model_name),
                )
                if selected_model != gemini_client.model_name:
                    st.session_state["active_gemini_model"] = selected_model
                    gemini_client.set_model(selected_model)
                    st.success(f"Switched active model to {selected_model}.")

                b1, b2, b3 = st.columns(3)
                with b1:
                    if st.button("Test Gemini API", type="primary", use_container_width=True):
                        with st.spinner("Testing Gemini API..."):
                            ok, msg = gemini_client.test_connection()
                        if ok:
                            st.success(msg)
                        else:
                            st.error(msg)
                with b2:
                    if st.button("Refresh Models", use_container_width=True):
                        with st.spinner("Fetching models..."):
                            models = gemini_client.list_available_models()
                            st.session_state["discovered_flash_models"] = models
                        st.info(f"Found {len(models)} Flash model(s).")
                with b3:
                    if st.button("Test Database", use_container_width=True):
                        ok, msg = db_manager.test_connection()
                        if ok:
                            st.success(msg)
                        else:
                            st.error(msg)

                if not is_ready:
                    st.info(
                        "Add `GEMINI_API_KEY=your_key` in `.env` (never displayed or logged) and refresh."
                    )
