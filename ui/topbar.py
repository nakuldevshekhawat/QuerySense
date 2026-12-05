"""FINNOVA-matched Top Navigation Bar and shared header helpers for QuerySense."""

from __future__ import annotations

import streamlit as st

from ui.styles import BRAND_SVG
from utils.config import AppConfig


TOP_NAV_ITEMS = [
    "Overview",
    "SQL Workspace",
    "AI Query Assistant",
    "Analytics",
    "Query History",
    "Database Explorer",
]


def render_topbar(
    config: AppConfig,
    selected_page: str,
    badge_count: int,
    ai_ready: bool,
) -> None:
    """Render the FINNOVA-exact horizontal top bar: Logo | Badge + Dark Pill Nav | Action Icons."""
    col_logo, col_badge, col_nav, col_icons = st.columns([1.65, 0.45, 6.0, 1.75])

    with col_logo:
        st.markdown(
            f"""
            <div class="qs-brand-wrap">
              <div>{BRAND_SVG}</div>
              <div>
                <div class="qs-brand-name">QUERYSENSE</div>
                <div class="qs-brand-sub">{config.tagline}</div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_badge:
        st.markdown(
            f'<div style="padding-top:3px;"><span class="qs-count-pill">{badge_count}</span></div>',
            unsafe_allow_html=True,
        )

    with col_nav:
        with st.container(key="qs_nav_pill"):
            nav_cols = st.columns([1.0, 1.25, 1.55, 0.95, 1.2, 1.45])
            for idx, page_name in enumerate(TOP_NAV_ITEMS):
                with nav_cols[idx]:
                    is_active = selected_page == page_name
                    label = f"+ {page_name}" if is_active else page_name
                    if st.button(
                        label,
                        key=f"top_nav_{page_name}",
                        type="primary" if is_active else "secondary",
                        use_container_width=True,
                    ):
                        if selected_page != page_name:
                            st.session_state["nav_page"] = page_name
                            st.rerun()

    with col_icons:
        with st.container(key="qs_top_actions"):
            ic1, ic2, ic3, ic4, ic5 = st.columns(5)
            with ic1:
                if st.button("▤", key="top_ic_sql", help="SQL Workspace", use_container_width=True):
                    st.session_state["nav_page"] = "SQL Workspace"
                    st.rerun()
            with ic2:
                if st.button("◔", key="top_ic_ana", help="Analytics", use_container_width=True):
                    st.session_state["nav_page"] = "Analytics"
                    st.rerun()
            with ic3:
                if st.button("◫", key="top_ic_db", help="Database Explorer", use_container_width=True):
                    st.session_state["nav_page"] = "Database Explorer"
                    st.rerun()
            with ic4:
                if st.button(
                    "⚙",
                    key="top_ic_settings",
                    help="Settings",
                    type="primary" if selected_page == "Settings" else "secondary",
                    use_container_width=True,
                ):
                    st.session_state["nav_page"] = "Settings"
                    st.rerun()
            with ic5:
                dot = "●" if ai_ready else "○"
                tip = f"AI Ready ({config.gemini_model})" if ai_ready else "Configure Gemini API Key"
                if st.button(dot, key="top_ic_status", help=tip, use_container_width=True):
                    st.session_state["nav_page"] = "Settings"
                    st.rerun()
