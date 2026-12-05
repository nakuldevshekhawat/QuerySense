"""Database Explorer redesigned in FINNOVA split-panel layout."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from database.schema_inspector import SchemaInspector
from ui.styles import render_page_header


def render_database_explorer(inspector: SchemaInspector) -> None:
    """Render FINNOVA-styled Database Explorer with left table list and right purple detail panel."""
    render_page_header(
        st,
        "Database Explorer",
        "Inspect tables, column data types, primary/foreign keys, relationships, and sample rows.",
        cta_label="+ Ask About Schema",
        cta_target_page="AI Query Assistant",
    )

    schemas = inspector.get_full_schema()
    if not schemas:
        st.warning("No tables found in the database.")
        return

    if "db_selected_table" not in st.session_state:
        st.session_state["db_selected_table"] = schemas[0].name

    # Top 4 summary cards in FINNOVA white style
    total_records = sum(s.row_count for s in schemas)
    total_cols = sum(len(s.columns) for s in schemas)
    rels = inspector.get_relationships()
    c1, c2, c3, c4 = st.columns(4)
    cards = [
        ("Tables", str(len(schemas)), "E-commerce schema"),
        ("Total Columns", str(total_cols), "Typed attributes"),
        ("Relationships", str(len(rels)), "Foreign-key links"),
        ("Total Records", f"{total_records:,}", "Deterministic dataset"),
    ]
    for col_w, (lbl, val, foot) in zip((c1, c2, c3, c4), cards):
        with col_w:
            st.markdown(
                f"""
                <div class="qs-light-card">
                  <div style="font-size:0.78rem;color:#6B7280;font-weight:600;">{lbl}</div>
                  <div style="font-size:1.65rem;font-weight:800;color:#111827;margin-top:4px;">{val}</div>
                  <div style="font-size:0.74rem;color:#5B53F6;font-weight:600;margin-top:4px;">{foot}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # Bottom Dark Navy Container: Left table list + Right purple detail panel
    with st.container(key="qs_dark_panel_explorer"):
        if "db_subtab" not in st.session_state:
            st.session_state["db_subtab"] = "Columns"

        _, tab_center, _ = st.columns([1.4, 2.2, 1.4])
        with tab_center:
            with st.container(key="qs_dark_tabs_explorer"):
                t1, t2, t3 = st.columns(3)
                for col_w, t_name in zip((t1, t2, t3), ("Columns", "Sample Rows", "Relationships")):
                    with col_w:
                        if st.button(
                            t_name,
                            key=f"db_tab_{t_name}",
                            type="primary" if st.session_state["db_subtab"] == t_name else "secondary",
                            use_container_width=True,
                        ):
                            st.session_state["db_subtab"] = t_name
                            st.rerun()

        left_col, right_col = st.columns([1.0, 1.85])
        with left_col:
            st.markdown(
                "<div style='font-size:1rem;font-weight:700;color:#F8FAFC;margin-bottom:0.55rem;'>Schema Tables</div>",
                unsafe_allow_html=True,
            )
            with st.container(key="qs_left_list_explorer"):
                for tbl in schemas:
                    is_sel = st.session_state["db_selected_table"] == tbl.name
                    pk_str = ", ".join(tbl.primary_keys) or "—"
                    if st.button(
                        f"{tbl.name}\n{tbl.row_count} rows  |  {len(tbl.columns)} cols  |  PK: {pk_str}",
                        key=f"db_tbl_{tbl.name}",
                        type="primary" if is_sel else "secondary",
                        use_container_width=True,
                    ):
                        st.session_state["db_selected_table"] = tbl.name
                        st.rerun()

        sel_name = st.session_state["db_selected_table"]
        sel_schema = next((s for s in schemas if s.name == sel_name), schemas[0])

        with right_col:
            with st.container(key="qs_purple_detail_explorer"):
                pk_disp = ", ".join(sel_schema.primary_keys) or "None"
                fk_cnt = len(sel_schema.foreign_keys)
                st.markdown(
                    f"""
                    <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:12px;">
                      <div>
                        <div style="font-size:0.74rem;opacity:0.84;">Selected Table</div>
                        <div style="font-size:1.38rem;font-weight:800;">{sel_schema.name} <span class="qs-pill qs-pill-glass" style="margin-left:8px;">{sel_schema.row_count} rows</span></div>
                      </div>
                      <div>
                        <div style="font-size:0.74rem;opacity:0.84;">Primary Key</div>
                        <div style="font-size:1rem;font-weight:700;">{pk_disp}</div>
                      </div>
                      <div>
                        <div style="font-size:0.74rem;opacity:0.84;">Foreign Keys</div>
                        <div style="font-size:1rem;font-weight:700;">{fk_cnt} link(s)</div>
                      </div>
                    </div>
                    <div class="qs-glass-grid">
                      <div class="qs-glass-card">
                        <div class="qs-glass-val">{len(sel_schema.columns)}</div>
                        <div class="qs-glass-lbl">Columns</div>
                      </div>
                      <div class="qs-glass-card">
                        <div class="qs-glass-val">{sel_schema.row_count}</div>
                        <div class="qs-glass-lbl">Record count</div>
                      </div>
                      <div class="qs-glass-card">
                        <div class="qs-glass-val">{fk_cnt}</div>
                        <div class="qs-glass-lbl">Outgoing FKs</div>
                      </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                active_tab = st.session_state["db_subtab"]
                if active_tab == "Columns":
                    col_rows = [
                        {
                            "Column": c.name,
                            "Type": c.data_type,
                            "PK": "PK" if c.primary_key else "",
                            "Foreign Key": c.foreign_key or "—",
                            "Nullable": "Yes" if c.nullable else "No",
                        }
                        for c in sel_schema.columns
                    ]
                    st.dataframe(pd.DataFrame(col_rows), use_container_width=True, hide_index=True)
                elif active_tab == "Sample Rows":
                    limit = st.slider("Sample Rows", min_value=5, max_value=50, value=10, step=5)
                    sample_df = inspector.get_sample_rows(sel_schema.name, limit=limit)
                    st.dataframe(sample_df, use_container_width=True, hide_index=True)
                else:
                    rel_rows = [
                        {
                            "From": f"{r['from_table']}.{r['from_column']}",
                            "To": f"{r['to_table']}.{r['to_column']}",
                        }
                        for r in rels
                    ]
                    st.dataframe(pd.DataFrame(rel_rows), use_container_width=True, hide_index=True)

                b1, b2 = st.columns(2)
                with b1:
                    if st.button("Query in SQL Workspace", key="db_open_ws", use_container_width=True):
                        st.session_state["workspace_sql"] = f"SELECT * FROM {sel_schema.name} LIMIT 20;"
                        st.session_state["nav_page"] = "SQL Workspace"
                        st.rerun()
                with b2:
                    if st.button("Ask AI About Table", key="db_ask_ai", type="primary", use_container_width=True):
                        st.session_state["queued_question"] = f"Summarize records in {sel_schema.name}."
                        st.session_state["nav_page"] = "AI Query Assistant"
                        st.rerun()
