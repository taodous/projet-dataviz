"""Axis 1: Adoption and usage (interface only; analysis in src/so_ai/axes/adoption.py).

Question for Numeum: Who uses AI at work, which tools, and how often?

Page layout:
    sidebar     shared population filters (components.sidebar_filters)
    top         axis filters: compare by (zone, experience, organisation size, role) and geography
    section 1   who uses AI at work, and daily           (UsesAI, AIFreq_1..4)
    section 2   which kinds of AI tools                  (AISelect)
    section 3   how often each kind of tool is used      (AIFreq_1..4)
    section 4   how intensively: hours per day, tools    (AIDaily, AIToolCount)
    section 5   which products and model vendors         (AICodeAgentHaveWorkedWith, LLMHaveWorkedWith)
Every figure has a population caption with its computed n.
"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import components as ui
from so_ai import population as pop
from so_ai.axes import adoption as ad

st.set_page_config(page_title="Adoption and usage | SO Survey 2026", layout="wide")

df_all = ui.get_survey()
filters = ui.sidebar_filters(df_all)
df_filtered = pop.apply_filters(df_all, filters)

ui.axis_header("Axis 1: Adoption and usage", owner="Abderrahmane",
               question="Who uses AI at work, which tools, and how often?")

# Ordered (sequential) blues for ordered groups and ordered answers. Zones keep their own colours.
BLUES = ["#c6dbf5", "#93bcec", "#5f9be0", "#2f78cf", "#1b5aa6", "#123f78", "#0b2a52"]


def ramp(labels: list[str]) -> dict[str, str]:
    """Spread the blue ramp over an ordered list of labels (light = low, dark = high)."""
    k = len(labels)
    idx = [round(i * (len(BLUES) - 1) / max(k - 1, 1)) for i in range(k)]
    return {label: BLUES[i] for label, i in zip(labels, idx)}


# ---------------------------------------------------------------- axis filters
st.markdown("#### Explore")
c1, c2 = st.columns(2)
by = c1.selectbox(
    "Compare by", list(ad.GROUPINGS), key="adoption_by",
    format_func=lambda k: ad.GROUPINGS[k].label,
    help="Each chart shows one bar or dot per group.",
)
scope = c2.selectbox(
    "Geography", list(ad.SCOPES), key="adoption_scope", disabled=(by == "zone"),
    help="Used when comparing by experience, organisation size or role. "
         "Comparing by zone always shows France, the rest of the EU and the rest of the world.",
)

base = df_filtered if by == "zone" else ad.restrict_scope(df_filtered, scope)
df, groups = ad.prepare(base, by)
df = df[df["Group"].isin(groups)]          # respondents without a group are left out
colors = ui.ZONE_COLORS if by == "zone" else ramp(groups)
grouping_label = ad.GROUPINGS[by].label.lower()
where = "" if by == "zone" else f"living in {scope}, "
population = f"{where}{pop.describe_filters(filters)}, by {grouping_label}"


def fig_caption(column: str, table: pd.DataFrame, note: str = "", label: str | None = None) -> None:
    """Population caption under a figure: total n plus the n of each group.

    n counts the respondents who answered `column`; `label` is the question name shown.
    """
    n_by_group = table.groupby("group")["n"].first().reindex(groups).fillna(0).astype(int)
    ui.small_group_warning(n_by_group.to_dict())
    per_group = ", ".join(f"{g} {n:,}" for g, n in n_by_group.items())
    who = f"{population}, who answered {label or column}"
    st.caption(f"{pop.caption(pop.answered(df, column), who)} ({per_group}). {note}".strip())


def stacked_bars(table: pd.DataFrame, order: list[str], x_title: str,
                 dark_first: bool = False) -> go.Figure:
    """100% stacked horizontal bars: one bar per group, one segment per (ordered) answer.

    The most intensive answer gets the darkest blue (dark_first=True when it comes first in `order`).
    """
    answer_colors = ramp(list(reversed(order)) if dark_first else order)
    fig = go.Figure()
    for answer in order:
        part = table[table["answer"] == answer].set_index("group").reindex(groups).reset_index()
        fig.add_trace(go.Bar(
            y=part["group"], x=part["share"] * 100, name=answer, orientation="h",
            marker=dict(color=answer_colors[answer], line=dict(color="white", width=1)),
            customdata=part[["count", "n"]].values,
            hovertemplate=f"<b>%{{y}}</b><br>{answer}: %{{x:.1f}}%"
                          "<br>%{customdata[0]:,} of %{customdata[1]:,} respondents<extra></extra>",
        ))
    fig.update_layout(barmode="stack", bargap=0.35, legend_traceorder="normal")
    fig.update_yaxes(categoryorder="array", categoryarray=list(reversed(groups)))
    fig.update_xaxes(ticksuffix="%", range=[0, 100])
    return ui.style(fig, height=110 + 55 * len(groups), x_title=x_title)


# ---------------------------------------------------------------- 1. who uses AI
summary = ad.summary_by_group(df, groups)

st.divider()
st.subheader("1. Who uses AI at work, and every day?")

if by == "zone":
    s = summary.set_index("group")
    fr, eu = s.loc[pop.FRANCE], s.loc[pop.EU_EXCL_FR]
    t1, t2, t3 = st.columns(3)
    t1.metric("Use AI tools at work", f"{fr.uses_ai:.0%} in France",
              f"{ad.gap_pp(summary, 'uses_ai', pop.FRANCE, pop.EU_EXCL_FR):+.0f} pts vs EU ({eu.uses_ai:.0%})")
    t1.caption(f"n = {int(fr.n_uses_ai):,} in France, {int(eu.n_uses_ai):,} in the rest of the EU (answered AISelect)")
    t2.metric("AI users who use a tool daily", f"{fr.daily:.0%} in France",
              f"{ad.gap_pp(summary, 'daily', pop.FRANCE, pop.EU_EXCL_FR):+.0f} pts vs EU ({eu.daily:.0%})")
    t2.caption(f"n = {int(fr.n_daily):,} in France, {int(eu.n_daily):,} in the rest of the EU (answered AIFreq)")
    t3.metric("Median number of AI tools per week", f"{fr.median_tools:.0f} in France",
              f"{eu.median_tools:.0f} in the rest of the EU", delta_color="off")
    t3.caption(f"n = {int(fr.n_tools):,} in France, {int(eu.n_tools):,} in the rest of the EU (answered AIToolCount)")

indicators = pd.concat([
    summary.assign(indicator="Use AI tools at work", share=summary.uses_ai, n=summary.n_uses_ai),
    summary.assign(indicator="AI users: use at least one tool daily", share=summary.daily, n=summary.n_daily),
])
fig = ui.dot_plot(indicators, y="indicator", x="share", color="group",
                  order=["Use AI tools at work", "AI users: use at least one tool daily"], colors=colors)
st.plotly_chart(ui.style(fig, height=240, x_title="Share of respondents who answered (%)"), width="stretch")
ui.small_group_warning(summary.set_index("group")["n_uses_ai"].to_dict())
st.caption(
    f"{pop.caption(df, population, 'AISelect')}. The daily share is computed among AI users who "
    f"answered the frequency questions (AIFreq_1..4, n = {int(summary.n_daily.sum()):,}). "
    f"Hover a dot for its n. {pop.MISSING_RULE}"
)
with st.expander("Data table"):
    st.dataframe(
        summary.assign(uses_ai=lambda t: (t.uses_ai * 100).round(1), daily=lambda t: (t.daily * 100).round(1))
               .rename(columns={"uses_ai": "use AI (%)", "daily": "daily, among users (%)",
                                "median_tools": "median tools / week"}),
        hide_index=True, width="stretch",
    )

# ---------------------------------------------------------------- 2. kinds of tools
st.divider()
st.subheader("2. Which kinds of AI tools?")
users_only = st.toggle("Among AI users only", key="adoption_users_only",
                       help="Off: share of all respondents who answered (non-users included). "
                            "On: share of the respondents who use at least one AI tool.")
kinds = ad.tool_kinds_by_group(df, groups, users_only=users_only)
fig = ui.grouped_bars(kinds, "answer", "share", "group", list(ad.TOOL_KINDS), colors)
st.plotly_chart(ui.style(fig, height=170 + 40 * len(groups), x_title="Share of respondents (%)"),
                width="stretch")
fig_caption("AISelect", kinds,
            ("AI users only. " if users_only else "")
            + "Several answers possible: shares do not sum to 100%.")

# ---------------------------------------------------------------- 3. frequency
st.divider()
st.subheader("3. How often is each kind of tool used?")
tool_kind = st.selectbox("Kind of AI tool", list(ad.TOOL_KINDS), key="adoption_tool_kind")
freq = ad.frequency_by_group(df, tool_kind, groups)
st.plotly_chart(stacked_bars(freq, ad.FREQ_ORDER, "Share of the users of this kind of tool (%)",
                             dark_first=True),
                width="stretch")
fig_caption(ad.TOOL_KINDS[tool_kind], freq,
            f"Asked of the respondents who selected “{tool_kind}”. Shares sum to 100% in each group.")

# ---------------------------------------------------------------- 4. intensity
st.divider()
st.subheader("4. How intensively?")
intensity = st.radio("Measure", ["Hours of the workday with AI", "Number of AI tools per week"],
                     horizontal=True, key="adoption_intensity")
if intensity == "Hours of the workday with AI":
    hours = ad.daily_time_by_group(df, groups)
    st.plotly_chart(stacked_bars(hours, ad.DAILY_TIME_ORDER, "Share of daily AI users (%)"), width="stretch")
    fig_caption("AIDaily", hours, "Asked of the respondents who use AI tools daily. Shares sum to 100%.")
else:
    counts = ad.tool_count_by_group(df, groups)
    st.plotly_chart(stacked_bars(counts, ad.TOOL_COUNT_ORDER, "Share of respondents who answered (%)"),
                    width="stretch")
    fig_caption("ToolCountBand", counts, label="AIToolCount", note=
                f"Distinct AI tools used in a typical week. Answers above "
                f"{ad.MAX_TOOL_COUNT} are treated as invalid and excluded. Shares sum to 100%.")

# ---------------------------------------------------------------- 5. products
st.divider()
st.subheader("5. Which coding agents and model vendors?")
p1, p2 = st.columns([2, 1])
question = p1.radio("Products", list(ad.PRODUCT_QUESTIONS), horizontal=True, key="adoption_products")
top = p2.slider("Number of products shown", 5, 15, 10, key="adoption_top")
column = ad.PRODUCT_QUESTIONS[question]
products = ad.products_by_group(df, column, groups, top=top)
order = ad.top_products(df, column, top)
fig = ui.grouped_bars(products, "answer", "share", "group", order, colors)
st.plotly_chart(ui.style(fig, height=140 + top * (18 + 12 * len(groups)),
                         x_title="Share of respondents who answered (%)"), width="stretch")
fig_caption(column, products,
            "Used in the past year. Products ranked by their share across all the groups shown. "
            "Several answers possible: shares do not sum to 100%.")

# ---------------------------------------------------------------- reading guide
st.divider()
with st.expander("How to read this page"):
    st.markdown(f"""
- **Population:** the sidebar filters apply to every page; *Compare by* and *Geography* apply to this page only.
  Respondents without an answer to the comparison question (or "I don't know" for organisation size) are left out.
- **Use AI at work** comes from *“Do you currently use AI tools or AI agents in your role at work?”* (`AISelect`):
  a respondent uses AI unless they picked "I don't use AI tools".
- **Daily** means at least one kind of AI tool used daily (`AIFreq_1..4`, asked of AI users only).
- **Experience bands** come from `WorkExp` (years of professional work).
- {pop.MISSING_RULE}
- {pop.VOLUNTEER_WARNING}
""")
