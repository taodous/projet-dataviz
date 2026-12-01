"""Axis 4: Employers and governance (interface only; analysis in src/so_ai/axes/organisations.py)."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import components as ui
from so_ai import population as pop
from so_ai.axes import organisations as org

st.set_page_config(page_title="Employers and governance | SO Survey 2026", layout="wide")

# 1. Load cached data & apply global sidebar population filters
df_all = ui.get_survey()
filters = ui.sidebar_filters(df_all)
df_pop = pop.apply_filters(df_all, filters)

# 2. Header
ui.axis_header(
    "Axis 4: Employers and governance",
    owner="Ghali",
    question="How do organisations frame, equip and measure AI use?",
)

st.markdown(
    "For **Numeum**, understanding the gap between France and the rest of the EU requires "
    "looking inside organisations: **do employers provide approved tools and clear governance "
    "(`AIUse`, `AIAdopt`), fund experimentation (`AITry`, `TechBudget`), and track usage (`AIToken`)?**"
)

# 3. Axis-specific interactive filters (kept in session_state)
st.subheader("Filter by organisation profile")
col_f1, col_f2, col_f3 = st.columns([2, 2, 1])

org_size_options = sorted(df_pop["OrgSize"].dropna().unique()) if "OrgSize" in df_pop.columns else []
industry_options = sorted(df_pop["Industry"].dropna().unique()) if "Industry" in df_pop.columns else []

with col_f1:
    selected_sizes = st.multiselect(
        "Organisation size (OrgSize)",
        org_size_options,
        key="axis4_org_size",
        help="Leave empty to include all organisation sizes.",
    )
with col_f2:
    selected_industries = st.multiselect(
        "Industry sector (Industry)",
        industry_options,
        key="axis4_industry",
        help="Leave empty to include all industries.",
    )
with col_f3:
    include_row = st.checkbox(
        "Show Rest of World",
        value=False,
        key="axis4_show_row",
    )

zones_displayed = pop.ZONES if include_row else [pop.FRANCE, pop.EU_EXCL_FR]
zone_colors = {z: ui.ZONE_COLORS[z] for z in zones_displayed}

df = org.filter_organisation_scope(
    df_pop,
    org_sizes=selected_sizes,
    industries=selected_industries,
)

extra_scope_parts = []
if selected_sizes:
    extra_scope_parts.append(f"org size: {', '.join(selected_sizes[:2])}" + ("..." if len(selected_sizes) > 2 else ""))
if selected_industries:
    extra_scope_parts.append(f"industry: {', '.join(selected_industries[:2])}" + ("..." if len(selected_industries) > 2 else ""))
extra_scope = "; ".join(extra_scope_parts) if extra_scope_parts else None

st.divider()

# 4. Section A: Headline governance & framing KPIs (France vs EU)
st.subheader("1. Governance & enablement snapshot: France vs. Rest of the EU")

kpi_df = org.governance_kpi_summary(df, zones=zones_displayed)
if not kpi_df.empty:
    kpi_cols = st.columns(4)
    for idx, (key, label, col_name, _, _) in enumerate(org.GOVERNANCE_KPIS):
        sub_kpi = kpi_df[kpi_df["key"] == key].set_index("zone")
        if pop.FRANCE in sub_kpi.index and pd.notna(sub_kpi.loc[pop.FRANCE, "share"]):
            fr_val = sub_kpi.loc[pop.FRANCE, "share"] * 100
            fr_n = int(sub_kpi.loc[pop.FRANCE, "n"])
            eu_val = sub_kpi.loc[pop.EU_EXCL_FR, "share"] * 100 if pop.EU_EXCL_FR in sub_kpi.index else float("nan")
            eu_n = int(sub_kpi.loc[pop.EU_EXCL_FR, "n"]) if pop.EU_EXCL_FR in sub_kpi.index else 0
            delta_str = f"{fr_val - eu_val:+.1f} pts vs EU ({eu_val:.0f}%)" if pd.notna(eu_val) else None

            with kpi_cols[idx % 4]:
                st.metric(
                    label=f"{label} ({col_name})",
                    value=f"{fr_val:.1f}% in France",
                    delta=delta_str,
                )
                st.caption(f"France: n = {fr_n:,} | EU excl. FR: n = {eu_n:,} respondents")

ui.population_caption(df, filters, extra=extra_scope)
st.divider()

# 5. Section B: Interactive explorer across Framing, Equipping & Measuring questions
st.subheader("2. Deep dive: how organisations frame, equip and measure AI")

QUESTION_OPTIONS = {
    "AIUse — Organisational AI framing & guidance": "AIUse",
    "AIAdopt — Organisational AI adoption stage": "AIAdopt",
    "AITry — How respondents try / pilot AI at work": "AITry",
    "TechBudget — Technology & AI budget allocation": "TechBudget",
    "AIToken — AI token / usage measurement & consumption": "AIToken",
}
available_questions = {
    label: col for label, col in QUESTION_OPTIONS.items() if col in df.columns
}

selected_q_label = st.selectbox(
    "Select a survey dimension to compare across zones:",
    list(available_questions.keys()),
    key="axis4_question_select",
)
selected_col = available_questions[selected_q_label]

n_by_zone = org.n_by_zone_for_column(df, selected_col, zones=zones_displayed)
ui.small_group_warning(n_by_zone)

table_q, answer_order = org.framing_by_zone(df, column=selected_col, zones=zones_displayed, top_n=8)

if table_q.empty or not answer_order:
    st.warning(f"No non-missing responses available for `{selected_col}` under the current filters.")
else:
    chart_type = st.radio(
        "Chart view",
        ["Grouped horizontal bars", "Dot plot (gap view)"],
        horizontal=True,
        key="axis4_chart_type",
    )
    if chart_type == "Grouped horizontal bars":
        fig = ui.grouped_bars(
            table_q,
            category="answer",
            value="share",
            group="group",
            order=answer_order,
            colors=zone_colors,
        )
    else:
        fig = ui.dot_plot(
            table_q,
            y="answer",
            x="share",
            color="group",
            order=answer_order,
            colors=zone_colors,
        )

    fig = ui.style(
        fig,
        height=max(320, 52 * len(answer_order)),
        x_title="Share of respondents who answered (%)",
    )
    st.plotly_chart(fig, use_container_width=True)

    with st.expander("View exact counts and shares table"):
        display_tbl = table_q.copy()
        display_tbl["share (%)"] = (display_tbl["share"] * 100).round(1)
        st.dataframe(
            display_tbl[["group", "answer", "count", "n", "share (%)"]],
            use_container_width=True,
            hide_index=True,
        )

ui.population_caption(df, filters, column=selected_col, extra=extra_scope)
st.divider()

# 6. Section C: Structural breakdown by Organisation Size (OrgSize)
st.subheader("3. Does organisation size drive AI governance?")

zone_choice_size = st.radio(
    "Zone for organisation-size breakdown:",
    [pop.FRANCE, pop.EU_EXCL_FR, "All filtered respondents"],
    horizontal=True,
    key="axis4_size_zone",
)
zone_param = None if zone_choice_size == "All filtered respondents" else zone_choice_size

size_table, size_order = org.governance_by_org_size(
    df,
    column=selected_col,
    zone_filter=zone_param,
)

if size_table.empty:
    st.info("Not enough data to display the breakdown by organisation size for this selection.")
else:
    top_answers = answer_order[:4]
    size_filtered = size_table[size_table["answer"].isin(top_answers)].copy()

    fig_size = go.Figure()
    for ans in top_answers:
        part = size_filtered[size_filtered["answer"] == ans].set_index("group").reindex(size_order).reset_index()
        fig_size.add_trace(
            go.Bar(
                x=part["group"],
                y=part["share"] * 100,
                name=ans[:55] + ("..." if len(ans) > 55 else ""),
                customdata=part[["count", "n"]].values,
                hovertemplate=(
                    "<b>%{x}</b><br>%{y:.1f}% of respondents"
                    "<br>%{customdata[0]:,} of %{customdata[1]:,} respondents<extra></extra>"
                ),
            )
        )
    fig_size.update_layout(barmode="group")
    fig_size = ui.style(
        fig_size,
        height=380,
        x_title="Organisation size (OrgSize)",
        y_title="Share of respondents (%)",
    )
    fig_size.update_yaxes(ticksuffix="%")
    st.plotly_chart(fig_size, use_container_width=True)

    # Show n per OrgSize bucket
    n_size_df = (
        size_table[["group", "n"]]
        .drop_duplicates()
        .rename(columns={"group": "Organisation size", "n": "Respondents (n)"})
    )
    st.caption(
        "Respondents per size bucket: "
        + " | ".join(f"{r['Organisation size']}: n = {int(r['Respondents (n)']):,}" for _, r in n_size_df.iterrows())
    )

sub_for_caption = df[df["Zone"] == zone_param] if zone_param else df
ui.population_caption(
    sub_for_caption,
    filters,
    column=selected_col,
    extra=f"zone: {zone_choice_size}" + (f", {extra_scope}" if extra_scope else ""),
)
st.caption(pop.MISSING_RULE)