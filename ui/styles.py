"""FINNOVA-inspired light-lavender, dark-pill-nav, and purple-accent design system for QuerySense."""

from __future__ import annotations

from typing import Optional
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


BRAND_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40" width="34" height="34" fill="none">
  <defs>
    <linearGradient id="finnovaBrandGrad" x1="4" y1="4" x2="36" y2="36" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#5B53F6"/>
      <stop offset="100%" stop-color="#8B84FF"/>
    </linearGradient>
  </defs>
  <rect x="2" y="2" width="36" height="36" rx="11" fill="url(#finnovaBrandGrad)" fill-opacity="0.12"/>
  <path d="M11 27V13L20 22V13" stroke="url(#finnovaBrandGrad)" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M20 22L29 13V27" stroke="#5B53F6" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>
  <circle cx="29" cy="27" r="2.6" fill="#635BFF"/>
</svg>
"""


FINNOVA_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

:root {
    --fn-outer-bg: #EDEEF6;
    --fn-shell-bg: #FFFFFF;
    --fn-card-bg: #FFFFFF;
    --fn-muted-bg: #F6F7FB;
    --fn-dark-navy: #141522;
    --fn-dark-item: #1D1F30;
    --fn-purple: #5D55F6;
    --fn-purple-light: #7E76FF;
    --fn-border: #ECEEF5;
    --fn-text: #111827;
    --fn-subtext: #6B7280;
}

/* Outer soft lavender canvas */
html, body, [data-testid="stAppViewContainer"], .stApp {
    background-color: var(--fn-outer-bg) !important;
    color: var(--fn-text);
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
}

/* Hide Streamlit default sidebar and chrome completely */
section[data-testid="stSidebar"],
[data-testid="collapsedControl"],
#MainMenu,
footer {
    display: none !important;
    visibility: hidden !important;
}

header[data-testid="stHeader"] {
    background: transparent !important;
    height: 0 !important;
}

/* Main rounded white dashboard shell */
[data-testid="stMainBlockContainer"],
.block-container {
    background-color: var(--fn-shell-bg) !important;
    border-radius: 26px !important;
    box-shadow: 0 20px 55px rgba(20, 24, 55, 0.07) !important;
    max-width: 1340px !important;
    margin: 1.1rem auto 1.6rem auto !important;
    padding: 1.35rem 1.9rem 1.9rem 1.9rem !important;
    border: 1px solid rgba(255, 255, 255, 0.9) !important;
}

/* Typography resets */
h1, h2, h3, h4, p, span, div, label {
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
}

code, pre, [data-testid="stCode"] * {
    font-family: 'JetBrains Mono', monospace !important;
}

/* Topbar layout */
.qs-brand-wrap {
    display: flex;
    align-items: center;
    gap: 10px;
    padding-top: 2px;
}
.qs-brand-name {
    font-size: 1.05rem;
    font-weight: 800;
    letter-spacing: 0.04em;
    color: #111827;
    line-height: 1.1;
}
.qs-brand-sub {
    font-size: 0.7rem;
    color: #8A90A2;
    font-weight: 500;
    margin-top: 2px;
}

/* Counter pill next to nav */
.qs-count-pill {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    background: #F4F5FA;
    border: 1px solid #EAEBF3;
    color: #1F2437;
    font-weight: 700;
    font-size: 0.82rem;
    border-radius: 999px;
    padding: 0.5rem 0.85rem;
    min-width: 46px;
}

/* Top horizontal dark pill navigation container */
div[class*="st-key-qs_nav_pill"] {
    background: #141522 !important;
    border-radius: 999px !important;
    padding: 5px 8px !important;
    box-shadow: 0 10px 26px rgba(20, 21, 34, 0.16) !important;
}

div[class*="st-key-qs_nav_pill"] [data-testid="stHorizontalBlock"] {
    gap: 0.2rem !important;
    align-items: center !important;
}

div[class*="st-key-qs_nav_pill"] button {
    border-radius: 999px !important;
    height: 36px !important;
    min-height: 36px !important;
    padding: 0 0.55rem !important;
    font-size: 0.74rem !important;
    font-weight: 600 !important;
    white-space: nowrap !important;
    box-shadow: none !important;
    transition: all 0.16s ease !important;
}

div[class*="st-key-qs_nav_pill"] button[kind="secondary"],
div[class*="st-key-qs_nav_pill"] button[kind="secondary"] * {
    background: transparent !important;
    border: none !important;
    color: #CBD5E1 !important;
}

div[class*="st-key-qs_nav_pill"] button[kind="secondary"]:hover,
div[class*="st-key-qs_nav_pill"] button[kind="secondary"]:hover * {
    background: rgba(255, 255, 255, 0.08) !important;
    color: #FFFFFF !important;
}

div[class*="st-key-qs_nav_pill"] button[kind="primary"],
div[class*="st-key-qs_nav_pill"] button[kind="primary"] * {
    background: linear-gradient(135deg, #5B53F6, #7E75FF) !important;
    border: none !important;
    color: #FFFFFF !important;
    box-shadow: 0 4px 14px rgba(93, 85, 246, 0.45) !important;
}

/* Right-side compact action icon buttons */
div[class*="st-key-qs_top_actions"] button,
div[class*="st-key-qs_top_actions"] button * {
    color: #1F2437 !important;
}

div[class*="st-key-qs_top_actions"] button {
    background: #F6F7FB !important;
    border: 1px solid #EAEBF3 !important;
    border-radius: 12px !important;
    height: 38px !important;
    min-height: 38px !important;
    padding: 0 0.5rem !important;
    font-size: 0.92rem !important;
}

div[class*="st-key-qs_top_actions"] button:hover {
    background: #ECEEF8 !important;
    border-color: #D5D9EE !important;
}

div[class*="st-key-qs_top_actions"] button[kind="primary"],
div[class*="st-key-qs_top_actions"] button[kind="primary"] * {
    background: linear-gradient(135deg, #5B53F6, #7E75FF) !important;
    color: #FFFFFF !important;
    border: none !important;
}

/* Page header row */
.qs-fn-header {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 0.2rem 0 0.75rem 0;
}
.qs-fn-title {
    font-size: 1.72rem;
    font-weight: 800;
    color: #111827;
    letter-spacing: -0.025em;
    margin: 0;
    line-height: 1.15;
}
.qs-fn-subtitle {
    font-size: 0.84rem;
    color: #7D8496;
    font-weight: 500;
    margin-top: 3px;
}

/* Back button & header CTA */
div[class*="st-key-qs_back_btn"] button,
div[class*="st-key-qs_back_btn"] button * {
    color: #111827 !important;
}

div[class*="st-key-qs_back_btn"] button {
    background: #F6F7FB !important;
    border: 1px solid #EAEBF3 !important;
    border-radius: 999px !important;
    width: 38px !important;
    height: 38px !important;
    min-height: 38px !important;
    padding: 0 !important;
}

div[class*="st-key-qs_header_cta"] button[kind="primary"],
div[class*="st-key-qs_header_cta"] button[kind="primary"] * {
    color: #FFFFFF !important;
}

div[class*="st-key-qs_header_cta"] button[kind="primary"] {
    background: linear-gradient(135deg, #5B53F6, #7C73FF) !important;
    border: none !important;
    border-radius: 999px !important;
    height: 40px !important;
    font-weight: 600 !important;
    font-size: 0.84rem !important;
    box-shadow: 0 8px 20px rgba(91, 83, 246, 0.28) !important;
}

div[class*="st-key-qs_header_cta"] button[kind="secondary"],
div[class*="st-key-qs_header_cta"] button[kind="secondary"] * {
    color: #1F2437 !important;
}

div[class*="st-key-qs_header_cta"] button[kind="secondary"] {
    background: #F6F7FB !important;
    border: 1px solid #EAEBF3 !important;
    border-radius: 12px !important;
    height: 40px !important;
}

/* 4 Top KPI Cards */
.qs-fn-kpi {
    background: #FFFFFF;
    border: 1px solid #ECEEF5;
    border-radius: 20px;
    padding: 16px 18px 14px 18px;
    box-shadow: 0 8px 24px rgba(24, 29, 60, 0.04);
    height: 222px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    overflow: hidden;
}

.qs-fn-kpi-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
}

.qs-fn-kpi-label {
    font-size: 0.82rem;
    font-weight: 600;
    color: #374151;
}

.qs-fn-kpi-icon {
    width: 30px;
    height: 30px;
    border-radius: 10px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 0.85rem;
    font-weight: 700;
}

.qs-fn-kpi-value-row {
    display: flex;
    align-items: baseline;
    gap: 8px;
    margin-top: 6px;
}

.qs-fn-kpi-value {
    font-size: 1.7rem;
    font-weight: 800;
    color: #111827;
    letter-spacing: -0.02em;
    line-height: 1.1;
}

.qs-fn-kpi-unit {
    font-size: 0.88rem;
    font-weight: 600;
    color: #6B7280;
}

.qs-fn-kpi-delta {
    font-size: 0.74rem;
    font-weight: 600;
    margin-top: 4px;
}

.qs-fn-mini-cards {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 7px;
    margin-top: 10px;
}

.qs-fn-mini-tile {
    background: #F6F7FB;
    border: 1px solid #ECEEF5;
    border-radius: 12px;
    padding: 9px 8px;
    font-size: 0.7rem;
    color: #374151;
}

.qs-fn-mini-tile.active {
    background: linear-gradient(145deg, #5B53F6, #8178FF);
    border: none;
    color: #FFFFFF;
    box-shadow: 0 6px 16px rgba(91, 83, 246, 0.3);
}

/* Filter Toolbar */
.qs-filter-badge {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 0.82rem;
    font-weight: 700;
    color: #111827;
    padding-top: 8px;
}

.qs-filter-dot {
    background: #141522;
    color: #FFFFFF;
    width: 22px;
    height: 22px;
    border-radius: 999px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 0.72rem;
    font-weight: 700;
}

/* Style Streamlit inputs / selectboxes as soft FINNOVA pills */
div[data-baseweb="select"] > div,
div[data-testid="stTextInput"] input {
    background-color: #F6F7FB !important;
    border: 1px solid #EAEBF3 !important;
    border-radius: 999px !important;
    color: #111827 !important;
    font-size: 0.82rem !important;
}

div[data-baseweb="select"] *,
[data-baseweb="popover"] li,
[data-baseweb="menu"] li {
    color: #111827 !important;
}

div[data-testid="stTextInput"] input::placeholder {
    color: #6B7280 !important;
    opacity: 1 !important;
}

div[data-testid="stTextArea"] textarea {
    background-color: #1D1F30 !important;
    border: 1px solid rgba(255, 255, 255, 0.16) !important;
    border-radius: 14px !important;
    color: #F8FAFC !important;
    font-family: 'JetBrains Mono', monospace !important;
}

/* Bottom Dark Navy Container */
div[class*="st-key-qs_dark_panel"] {
    background: #141522 !important;
    border-radius: 24px !important;
    padding: 1.25rem 1.35rem 1.35rem 1.35rem !important;
    margin-top: 0.45rem !important;
    color: #F8FAFC !important;
    box-shadow: 0 18px 40px rgba(17, 19, 34, 0.16) !important;
}

div[class*="st-key-qs_dark_panel"] [data-testid="stMarkdownContainer"] p,
div[class*="st-key-qs_dark_panel"] [data-testid="stCaptionContainer"] p,
div[class*="st-key-qs_dark_panel"] [data-testid="stWidgetLabel"] p {
    color: #F3F4F6 !important;
}

/* Floating white pill sub-tabs inside dark panel */
div[class*="st-key-qs_dark_tabs"] {
    background: #FFFFFF !important;
    border-radius: 999px !important;
    padding: 4px 6px !important;
    box-shadow: 0 8px 24px rgba(10, 12, 24, 0.25) !important;
    margin-bottom: 0.85rem !important;
}

div[class*="st-key-qs_dark_tabs"] button {
    border-radius: 999px !important;
    height: 32px !important;
    min-height: 32px !important;
    font-size: 0.78rem !important;
    font-weight: 700 !important;
    border: none !important;
}

div[class*="st-key-qs_dark_tabs"] button[kind="secondary"],
div[class*="st-key-qs_dark_tabs"] button[kind="secondary"] * {
    background: transparent !important;
    color: #1F2437 !important;
}

div[class*="st-key-qs_dark_tabs"] button[kind="primary"],
div[class*="st-key-qs_dark_tabs"] button[kind="primary"] * {
    background: linear-gradient(135deg, #5B53F6, #7C73FF) !important;
    color: #FFFFFF !important;
}

/* Left query list items inside dark panel */
div[class*="st-key-qs_left_list"] button {
    border-radius: 16px !important;
    padding: 0.75rem 0.9rem !important;
    text-align: left !important;
    justify-content: flex-start !important;
    min-height: 62px !important;
    margin-bottom: 0.35rem !important;
    transition: all 0.16s ease !important;
}

div[class*="st-key-qs_left_list"] button[kind="secondary"],
div[class*="st-key-qs_left_list"] button[kind="secondary"] * {
    color: #E5E7EB !important;
}

div[class*="st-key-qs_left_list"] button[kind="secondary"] {
    background: #1D1F30 !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
}

div[class*="st-key-qs_left_list"] button[kind="secondary"]:hover {
    background: #25283D !important;
    border-color: rgba(124, 115, 255, 0.45) !important;
}

div[class*="st-key-qs_left_list"] button[kind="primary"],
div[class*="st-key-qs_left_list"] button[kind="primary"] * {
    color: #FFFFFF !important;
}

div[class*="st-key-qs_left_list"] button[kind="primary"] {
    background: linear-gradient(135deg, #5B53F6, #7369FF) !important;
    border: none !important;
    box-shadow: 0 10px 24px rgba(91, 83, 246, 0.35) !important;
}

/* Right Purple Gradient Detail Card inside Dark Navy Panel */
div[class*="st-key-qs_purple_detail"] {
    background: linear-gradient(135deg, #554DE8 0%, #6E65F8 60%, #7C73FF 100%) !important;
    border-radius: 20px !important;
    padding: 1.25rem 1.35rem !important;
    color: #FFFFFF !important;
    box-shadow: 0 14px 32px rgba(85, 77, 232, 0.32) !important;
}

div[class*="st-key-qs_purple_detail"] [data-testid="stMarkdownContainer"] p,
div[class*="st-key-qs_purple_detail"] [data-testid="stMarkdownContainer"] strong,
div[class*="st-key-qs_purple_detail"] [data-testid="stCaptionContainer"] p,
div[class*="st-key-qs_purple_detail"] [data-testid="stWidgetLabel"] p {
    color: #FFFFFF !important;
}

/* Ensure selectboxes inside purple card keep dark readable text on light pill */
div[class*="st-key-qs_purple_detail"] div[data-baseweb="select"] > div {
    background-color: rgba(255, 255, 255, 0.96) !important;
}
div[class*="st-key-qs_purple_detail"] div[data-baseweb="select"] * {
    color: #111827 !important;
}

/* Translucent glass metric boxes inside purple card */
.qs-glass-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 10px;
    margin: 0.85rem 0;
}

.qs-glass-card {
    background: rgba(20, 21, 34, 0.24);
    border: 1px solid rgba(255, 255, 255, 0.22);
    border-radius: 15px;
    padding: 12px 14px;
    backdrop-filter: blur(8px);
}

.qs-glass-val {
    font-size: 1.15rem;
    font-weight: 700;
    color: #FFFFFF !important;
}

.qs-glass-lbl {
    font-size: 0.74rem;
    color: rgba(255, 255, 255, 0.88) !important;
    margin-top: 3px;
}

/* White pill button inside purple card — MUST have dark text! */
div[class*="st-key-qs_purple_detail"] button[kind="primary"],
div[class*="st-key-qs_purple_detail"] button[kind="primaryFormSubmit"] {
    background: #FFFFFF !important;
    color: #141522 !important;
    border: none !important;
    border-radius: 999px !important;
    font-weight: 700 !important;
    box-shadow: 0 4px 12px rgba(17, 24, 39, 0.14) !important;
}

div[class*="st-key-qs_purple_detail"] button[kind="primary"] *,
div[class*="st-key-qs_purple_detail"] button[kind="primaryFormSubmit"] * {
    color: #141522 !important;
}

div[class*="st-key-qs_purple_detail"] button[kind="secondary"],
div[class*="st-key-qs_purple_detail"] button[kind="secondaryFormSubmit"],
div[class*="st-key-qs_purple_detail"] [data-testid="stDownloadButton"] button {
    background: rgba(20, 21, 34, 0.34) !important;
    color: #FFFFFF !important;
    border: 1px solid rgba(255, 255, 255, 0.3) !important;
    border-radius: 12px !important;
}

div[class*="st-key-qs_purple_detail"] button[kind="secondary"] *,
div[class*="st-key-qs_purple_detail"] button[kind="secondaryFormSubmit"] *,
div[class*="st-key-qs_purple_detail"] [data-testid="stDownloadButton"] button * {
    color: #FFFFFF !important;
}

div[class*="st-key-qs_purple_detail"] button[kind="secondary"]:hover,
div[class*="st-key-qs_purple_detail"] [data-testid="stDownloadButton"] button:hover {
    background: rgba(20, 21, 34, 0.5) !important;
}

/* Expanders & SQL code blocks inside purple/dark panels */
div[class*="st-key-qs_purple_detail"] [data-testid="stExpander"] {
    background: rgba(20, 21, 34, 0.36) !important;
    border: 1px solid rgba(255, 255, 255, 0.22) !important;
    border-radius: 14px !important;
}
div[class*="st-key-qs_purple_detail"] [data-testid="stExpander"] summary,
div[class*="st-key-qs_purple_detail"] [data-testid="stExpander"] summary * {
    color: #FFFFFF !important;
}

div[class*="st-key-qs_dark_panel"] [data-testid="stCode"] pre {
    background-color: #141522 !important;
    color: #F8FAFC !important;
    border: 1px solid rgba(255, 255, 255, 0.14) !important;
    border-radius: 12px !important;
}

/* Alert banners & status widgets inside purple/dark panels: keep light background with crisp dark text */
div[class*="st-key-qs_dark_panel"] [data-testid="stAlert"],
div[class*="st-key-qs_purple_detail"] [data-testid="stAlert"] {
    border-radius: 14px !important;
}
div[class*="st-key-qs_dark_panel"] [data-testid="stAlert"] *,
div[class*="st-key-qs_purple_detail"] [data-testid="stAlert"] *,
div[class*="st-key-qs_dark_panel"] [data-testid="stAlert"] [data-testid="stMarkdownContainer"] *,
div[class*="st-key-qs_purple_detail"] [data-testid="stAlert"] [data-testid="stMarkdownContainer"] *,
div[class*="st-key-qs_dark_panel"] [data-testid="stStatusWidget"] *,
div[class*="st-key-qs_purple_detail"] [data-testid="stStatusWidget"] *,
div[class*="st-key-qs_dark_panel"] [data-testid="stStatusWidget"] [data-testid="stMarkdownContainer"] *,
div[class*="st-key-qs_purple_detail"] [data-testid="stStatusWidget"] [data-testid="stMarkdownContainer"] * {
    color: #111827 !important;
}

/* Input inside purple detail card */
div[class*="st-key-qs_purple_detail"] [data-testid="stTextInput"] input {
    background: rgba(255, 255, 255, 0.96) !important;
    color: #111827 !important;
    border: none !important;
}

/* Status pills (high specificity so container rules never override) */
.qs-pill {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 0.22rem 0.65rem;
    border-radius: 999px;
    font-size: 0.72rem;
    font-weight: 700;
}
div .qs-pill-white {
    background: #FFFFFF !important;
    color: #141522 !important;
}
div .qs-pill-glass {
    background: rgba(20, 21, 34, 0.34) !important;
    color: #FFFFFF !important;
}
div .qs-pill-success {
    background: #DCFCE7 !important;
    color: #166534 !important;
}
div .qs-pill-warn {
    background: #FEF3C7 !important;
    color: #92400E !important;
}
div .qs-pill-error {
    background: #FEE2E2 !important;
    color: #991B1B !important;
}

/* White light card for light sections */
.qs-light-card {
    background: #FFFFFF;
    border: 1px solid #ECEEF5;
    border-radius: 18px;
    padding: 1rem 1.15rem;
    box-shadow: 0 6px 20px rgba(24, 29, 60, 0.04);
    margin-bottom: 0.75rem;
}

/* Clarification highlight box inside purple detail card */
.qs-clarify-box {
    background: rgba(20, 21, 34, 0.42);
    border: 1px solid rgba(255, 255, 255, 0.28);
    border-radius: 16px;
    padding: 0.95rem 1.05rem;
    margin: 0.6rem 0 0.8rem 0;
}

[data-testid="stDataFrame"] {
    border-radius: 14px !important;
    overflow: hidden !important;
    border: 1px solid #ECEEF5 !important;
    background: #FFFFFF !important;
}
</style>
"""


def inject_theme(st_module) -> None:
    """Apply the FINNOVA-matched QuerySense design system."""
    st_module.markdown(FINNOVA_CSS, unsafe_allow_html=True)


def render_page_header(
    st_module,
    title: str,
    subtitle: str,
    cta_label: Optional[str] = None,
    cta_target_page: Optional[str] = None,
    show_back: bool = True,
) -> bool:
    """Render the FINNOVA header row: circular back btn + title/subtitle + right CTA."""
    cta_clicked = False
    col_back, col_title, col_actions = st_module.columns([0.48, 5.2, 2.1])

    with col_back:
        if show_back:
            with st_module.container(key=f"qs_back_btn_{title.lower().replace(' ', '_')}"):
                if st_module.button("←", key=f"back_btn_{title}", help="Back to Overview"):
                    st_module.session_state["nav_page"] = "Overview"
                    st_module.rerun()

    with col_title:
        st_module.markdown(
            f"""
            <div style="padding-top:1px;">
                <div class="qs-fn-title">{title}</div>
                <div class="qs-fn-subtitle">{subtitle}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_actions:
        if cta_label:
            with st_module.container(key=f"qs_header_cta_{title.lower().replace(' ', '_')}"):
                c1, c2 = st_module.columns([0.55, 2.0])
                with c1:
                    if st_module.button("⚙", key=f"hdr_gear_{title}", help="Open Settings"):
                        st_module.session_state["nav_page"] = "Settings"
                        st_module.rerun()
                with c2:
                    if st_module.button(cta_label, type="primary", key=f"hdr_cta_{title}", use_container_width=True):
                        if cta_target_page:
                            st_module.session_state["nav_page"] = cta_target_page
                            st_module.rerun()
                        cta_clicked = True
    return cta_clicked


def _svg_mini_bars(values: list[int], labels: list[str]) -> str:
    """Generate a compact purple-gradient vertical bar chart matching FINNOVA Card 2."""
    max_val = max(values) if values and max(values) > 0 else 1
    bars_svg: list[str] = []
    bar_w = 18
    gap = 20
    start_x = 12
    for idx, (val, lbl) in enumerate(zip(values[:6], labels[:6])):
        h = max(14, int((val / max_val) * 66))
        x = start_x + idx * (bar_w + gap)
        y = 74 - h
        opacity = "1.0" if idx == len(values[:6]) - 1 or val == max_val else "0.72"
        bars_svg.append(
            f'<rect x="{x}" y="{y}" width="{bar_w}" height="{h}" rx="5" fill="url(#fnBarGrad)" opacity="{opacity}"/>'
            f'<text x="{x + bar_w/2}" y="90" text-anchor="middle" font-size="9" fill="#9CA3AF" font-weight="600">{lbl[:4]}</text>'
        )
    return (
        '<svg viewBox="0 0 245 96" width="100%" height="94" xmlns="http://www.w3.org/2000/svg">'
        '<defs><linearGradient id="fnBarGrad" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%" stop-color="#5B53F6"/><stop offset="100%" stop-color="#C7D2FE"/>'
        '</linearGradient></defs>'
        + "".join(bars_svg)
        + "</svg>"
    )


def _svg_mini_line(points: list[float]) -> str:
    """Generate a smooth purple line chart with circular markers matching FINNOVA Card 3."""
    pts = points if len(points) >= 2 else [12.0, 15.0, 14.0, 19.0, 24.0, 22.0, 31.0, 38.0]
    pts = pts[-9:]
    min_v, max_v = min(pts), max(pts)
    span = (max_v - min_v) if max_v > min_v else 1.0
    coords: list[tuple[float, float]] = []
    for idx, val in enumerate(pts):
        x = 10 + (idx * (220 / max(1, len(pts) - 1)))
        y = 74 - ((val - min_v) / span) * 52
        coords.append((round(x, 1), round(y, 1)))

    poly = " ".join(f"{x},{y}" for x, y in coords)
    dots = "".join(
        f'<circle cx="{x}" cy="{y}" r="3.4" fill="#FFFFFF" stroke="#5B53F6" stroke-width="2.2"/>'
        for x, y in coords
    )
    return (
        '<svg viewBox="0 0 240 88" width="100%" height="88" xmlns="http://www.w3.org/2000/svg">'
        f'<polyline fill="none" stroke="#5B53F6" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" points="{poly}"/>'
        + dots
        + "</svg>"
    )


def _svg_schema_mini_illustration() -> str:
    """Clean compact architectural schema illustration matching FINNOVA Card 1's bottom area."""
    return """
    <svg viewBox="0 0 240 88" width="100%" height="88" xmlns="http://www.w3.org/2000/svg">
      <rect x="0" y="66" width="240" height="20" rx="6" fill="#F3F4F9"/>
      <rect x="18" y="20" width="28" height="46" rx="6" fill="#E8EAF6"/>
      <circle cx="32" cy="18" r="9" fill="#34D399" opacity="0.25"/>
      <circle cx="32" cy="18" r="4" fill="#10B981"/>
      <rect x="64" y="14" width="106" height="52" rx="8" fill="#1F2437"/>
      <rect x="72" y="22" width="90" height="36" rx="4" fill="#2D334D"/>
      <rect x="80" y="28" width="44" height="5" rx="2.5" fill="#7C73FF"/>
      <rect x="80" y="37" width="66" height="4" rx="2" fill="#94A3B8" opacity="0.7"/>
      <rect x="80" y="45" width="52" height="4" rx="2" fill="#94A3B8" opacity="0.5"/>
      <path d="M188 66 V28 L206 16" stroke="#1F2437" stroke-width="3" stroke-linecap="round" fill="none"/>
      <circle cx="209" cy="18" r="6" fill="#5B53F6" opacity="0.85"/>
    </svg>
    """


def render_finnova_kpi_row(
    st_module,
    total_tables: int,
    total_records: int,
    total_queries: int,
    successful_queries: int,
    table_counts: list[tuple[str, int]],
    recent_latencies: list[float],
    active_model: str,
    db_backend: str,
) -> None:
    """Render the exact 4-card FINNOVA statistics row adapted to QuerySense."""
    c1, c2, c3, c4 = st_module.columns(4)

    with c1:
        st_module.markdown(
            f"""
            <div class="qs-fn-kpi">
              <div>
                <div class="qs-fn-kpi-top">
                  <span class="qs-fn-kpi-label">Database Tables</span>
                  <span class="qs-fn-kpi-icon" style="background:#FEF2F2;color:#EF4444;">DB</span>
                </div>
                <div class="qs-fn-kpi-value-row">
                  <span class="qs-fn-kpi-value">{total_tables}</span>
                  <span class="qs-fn-kpi-unit">tables</span>
                </div>
                <div class="qs-fn-kpi-delta" style="color:#EF4444;">● Referential integrity active</div>
              </div>
              <div style="margin-top:4px;">{_svg_schema_mini_illustration()}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with c2:
        vals = [cnt for _, cnt in table_counts] or [20, 41, 15, 61, 41]
        lbls = [name for name, _ in table_counts] or ["cust", "ord", "prod", "item", "pay"]
        st_module.markdown(
            f"""
            <div class="qs-fn-kpi">
              <div>
                <div class="qs-fn-kpi-top">
                  <span class="qs-fn-kpi-label">Total Records</span>
                  <span class="qs-fn-kpi-icon" style="background:#EEF2FF;color:#5B53F6;">#</span>
                </div>
                <div class="qs-fn-kpi-value-row">
                  <span class="qs-fn-kpi-value">{total_records:,}</span>
                  <span class="qs-fn-kpi-unit">rows</span>
                </div>
                <div class="qs-fn-kpi-delta" style="color:#5B53F6;">↑ {total_tables} synced schema tables</div>
              </div>
              <div>{_svg_mini_bars(vals, lbls)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with c3:
        avg_lat = (
            f"{sum(recent_latencies)/len(recent_latencies):.1f} ms"
            if recent_latencies
            else "Ready"
        )
        st_module.markdown(
            f"""
            <div class="qs-fn-kpi">
              <div>
                <div class="qs-fn-kpi-top">
                  <span class="qs-fn-kpi-label">Total Queries</span>
                  <span class="qs-fn-kpi-icon" style="background:#ECFEFF;color:#0891B2;">⏱</span>
                </div>
                <div class="qs-fn-kpi-value-row">
                  <span class="qs-fn-kpi-value">{total_queries}</span>
                  <span class="qs-fn-kpi-unit">executed</span>
                </div>
                <div class="qs-fn-kpi-delta" style="color:#0891B2;">Avg latency: {avg_lat}</div>
              </div>
              <div>{_svg_mini_line(recent_latencies)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with c4:
        short_model = active_model.replace("gemini-", "G-")[:12]
        st_module.markdown(
            f"""
            <div class="qs-fn-kpi">
              <div>
                <div class="qs-fn-kpi-top">
                  <span class="qs-fn-kpi-label">Successful Queries</span>
                  <span class="qs-fn-kpi-icon" style="background:#DCFCE7;color:#16A34A;">✓</span>
                </div>
                <div class="qs-fn-kpi-value-row">
                  <span class="qs-fn-kpi-value">{successful_queries}</span>
                  <span class="qs-pill qs-pill-warn" style="font-size:0.68rem;">Read-Only</span>
                </div>
              </div>
              <div class="qs-fn-mini-cards">
                <div class="qs-fn-mini-tile">
                  <div style="font-weight:700;">{db_backend}</div>
                  <div style="color:#9CA3AF;margin-top:6px;">mode=ro</div>
                </div>
                <div class="qs-fn-mini-tile active">
                  <div style="font-weight:700;">{short_model}</div>
                  <div style="opacity:0.88;margin-top:6px;">Gemini AI</div>
                </div>
                <div class="qs-fn-mini-tile">
                  <div style="font-weight:700;">AST Safe</div>
                  <div style="color:#9CA3AF;margin-top:6px;">sqlglot</div>
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def build_plotly_chart(
    df: pd.DataFrame,
    chart_type: str,
    x_col: Optional[str] = None,
    y_col: Optional[str] = None,
    title: str = "Query Result Visualization",
    dark_surface: bool = False,
) -> Optional[go.Figure]:
    """Create a FINNOVA-styled Plotly chart (purple-indigo palette)."""
    if df is None or df.empty or chart_type == "none":
        return None

    numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
    non_numeric_cols = [c for c in df.columns if c not in numeric_cols]
    if not numeric_cols:
        return None

    resolved_y = y_col if (y_col in df.columns) else numeric_cols[0]
    resolved_x = (
        x_col
        if (x_col in df.columns)
        else (non_numeric_cols[0] if non_numeric_cols else df.columns[0])
    )

    palette = ["#5B53F6", "#8B84FF", "#38BDF8", "#10B981", "#F59E0B", "#EC4899"]

    if chart_type == "line":
        fig = px.line(
            df, x=resolved_x, y=resolved_y, markers=True, title=title, color_discrete_sequence=palette
        )
    elif chart_type == "pie":
        fig = px.pie(
            df.head(12),
            names=resolved_x,
            values=resolved_y,
            title=title,
            hole=0.46,
            color_discrete_sequence=palette,
        )
    else:
        fig = px.bar(
            df.head(25), x=resolved_x, y=resolved_y, title=title, color_discrete_sequence=palette
        )

    text_color = "#F8FAFC" if dark_surface else "#111827"
    grid_color = "rgba(255,255,255,0.12)" if dark_surface else "#ECEEF5"
    fig.update_layout(
        template="plotly_dark" if dark_surface else "plotly_white",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,0.04)" if dark_surface else "#FAFBFD",
        font=dict(family="Plus Jakarta Sans, sans-serif", color=text_color, size=12),
        title_font=dict(size=14, color=text_color),
        margin=dict(l=28, r=20, t=42, b=32),
        xaxis=dict(gridcolor=grid_color),
        yaxis=dict(gridcolor=grid_color),
        legend=dict(bgcolor="rgba(0,0,0,0)"),
    )
    return fig
