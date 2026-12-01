"""Axis 2: Trust and verification."""

import streamlit as st

import components as ui
from so_ai import population as pop
from so_ai.axes import trust

st.set_page_config(page_title="Trust and verification | SO Survey 2026", layout="wide")

df_all = ui.get_survey()
filters = ui.sidebar_filters(df_all)
df = pop.apply_filters(df_all, filters)

ui.axis_header(
    "Axis 2: Trust and verification",
    owner="Ilan",
    question="How far do respondents trust AI output, and how do they check it?",
)

zone_options = [zone for zone in pop.ZONES if zone in df["Zone"].dropna().unique()]
selected_zones = st.multiselect(
    "Compare zones",
    zone_options,
    default=zone_options,
    key="trust_zones",
)
display_zones = selected_zones or zone_options
ai_use = st.selectbox(
    "AI use at work",
    ["All respondents", "Use AI at work", "Do not use AI at work"],
    key="trust_ai_use",
)

if selected_zones:
    df = df[df["Zone"].isin(selected_zones)]
if ai_use == "Use AI at work":
    df = df[df["UsesAI"] == "Yes"]
elif ai_use == "Do not use AI at work":
    df = df[df["UsesAI"] == "No"]

ai_use_caption = f"AI use at work: {ai_use.lower()}"
st.markdown(
    "Explore trust, verification habits, and the risks respondents report. "
    "Missing answers are excluded from each question's denominator. Verification "
    "actions and costly AI mistakes are multi-select questions, so their shares "
    "do not sum to 100%."
)


def show_distribution(title: str, table, column: str, height: int = 430) -> None:
    st.subheader(title)
    has_answers = not table.empty and bool(table["n"].gt(0).any())
    if has_answers:
        ui.small_group_warning(
            table.drop_duplicates("group").set_index("group")["n"].to_dict()
        )
        order = table["answer"].drop_duplicates().tolist()
        fig = ui.grouped_bars(
            table, "answer", "share", "group", order,
            {zone: ui.ZONE_COLORS[zone] for zone in display_zones},
        )
        ui.style(fig, height=height, x_title="Share of respondents")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No answers are available for this population.")
    ui.population_caption(df, filters, column, extra=ai_use_caption)


show_distribution(
    "Trust in AI-generated output",
    trust.trust_by_zone(df, display_zones),
    "AITrust",
    height=470,
)
show_distribution(
    "Checking AI-generated answers before using them",
    trust.verification_by_zone(df, display_zones),
    "AIWorkNext",
    height=500,
)
show_distribution(
    "How well AI handles complex development tasks",
    trust.complexity_by_zone(df, display_zones),
    "AIComplex",
    height=460,
)
show_distribution(
    "AI mistakes that cost respondents or their teams time",
    trust.mistakes_by_zone(df, display_zones),
    "Disruption",
    height=540,
)
show_distribution(
    "Importance of source attribution when trusting an AI answer",
    trust.source_attribution_by_zone(df, display_zones),
    "KnowledgeSourceAI",
)
show_distribution(
    "Control over information AI tools can use",
    trust.information_control_by_zone(df, display_zones),
    "KnowAgentTrust",
    height=470,
)
