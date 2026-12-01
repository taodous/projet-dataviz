"""Axis 5: Skills and reluctance (interface only; analysis in src/so_ai/axes/skills.py).

Five views: did respondents learn AI last year, through which channels, why some avoid it,
how this changes with experience, and how learning relates to their attitude toward AI.
"""

import plotly.graph_objects as go
import streamlit as st

import components as ui
from so_ai import population as pop
from so_ai.axes import skills

st.set_page_config(page_title="Skills and reluctance | SO Survey 2026", layout="wide")

df_all = ui.get_survey()
filters = ui.sidebar_filters(df_all)
df = skills.add_experience_band(pop.apply_filters(df_all, filters))

ui.axis_header("Axis 5: Skills and reluctance", owner="Tao DOUS",
               question="How do respondents learn AI, and what holds them back?")
st.info(pop.VOLUNTEER_WARNING, icon="ℹ️")

# ---------------------------------------------------------------- filters of this axis
# Local to this page (keys prefixed "skills_"), on top of the shared sidebar filters.
c1, c2, c3 = st.columns(3)
zones = c1.multiselect("Zones to compare", pop.ZONES, default=[pop.FRANCE, pop.EU_EXCL_FR],
                       key="skills_zones")
bands = c2.multiselect("Years of professional experience", skills.EXPERIENCE_BANDS,
                       key="skills_bands", help="Empty = everyone, including respondents who did not answer.")
levels = c3.multiselect("Individual contributor or manager", sorted(df["ICorPM"].dropna().unique()),
                        key="skills_levels", help="Empty = everyone, including respondents who did not answer.")

if not zones:
    st.warning("Select at least one zone to compare.")
    st.stop()

if bands:
    df = df[df["Experience"].isin(bands)]
if levels:
    df = df[df["ICorPM"].isin(levels)]

colors = {z: ui.ZONE_COLORS[z] for z in pop.ZONES if z in zones}  # fixed colour per zone
first = next(iter(colors))  # charts are sorted by the first selected zone (France by default)

# Text describing the population, reused in every caption.
local = []
if bands:
    local.append("experience: " + ", ".join(bands))
if levels:
    local.append("level: " + (", ".join(levels) if len(levels) <= 2 else f"{len(levels)} selected"))
who = pop.describe_filters(filters) + "".join(f"; {p}" for p in local) + ", by zone of residence"
df_zones = df[df["Zone"].isin(zones)]


def caption_by_zone(table, column: str, note: str = "") -> None:
    """Caption with the total n and the n of each zone, plus a small-group warning."""
    n_zone = table.groupby("group")["n"].first().reindex(list(colors)).fillna(0).astype(int)
    ui.small_group_warning(n_zone.to_dict())
    detail = ", ".join(f"{z} {n:,}" for z, n in n_zone.items())
    st.caption(pop.caption(pop.answered(df_zones, column), who, column) + f" ({detail}). {note}")


# ---------------------------------------------------------------- 1. did they learn AI?
st.subheader("1. Did respondents learn AI last year, and where?")
st.markdown("*“In the last year, did you spend time learning AI programming or AI-enabled tooling "
            "on your own or at work?”* (one choice)")
learn = skills.learning_by_group(df_zones, "Zone", list(colors))
fig = ui.grouped_bars(learn, "answer", "share", "group", skills.LEARN_ORDER, colors)
st.plotly_chart(ui.style(fig, height=340, x_title="Share of respondents who answered (%)"), width="stretch")
caption_by_zone(learn, "LearnAI", "Shares sum to 100% within each zone. " + pop.MISSING_RULE)

at_work = learn[learn.answer.isin(skills.LEARNED_AT_WORK)].groupby("group")["share"].sum()
st.markdown("**Learned AI at work** (at work only, or both): " + ", ".join(
    f"{z} **{at_work.get(z, float('nan')):.0%}**" for z in colors) + " of respondents who answered.")

st.divider()

# ---------------------------------------------------------------- 2. channels
st.subheader("2. Through which channels?")
st.markdown("*“How did you learn to code for AI in the past year?”* (several answers possible), "
            "among respondents who answered.")
channels = skills.channels_by_group(df_zones, "Zone", list(colors))
order = skills.order_by_group(channels, first)
fig = ui.dot_plot(channels, y="answer", x="share", color="group", order=order, colors=colors)
st.plotly_chart(ui.style(fig, height=480, x_title="Share of respondents who answered (%)"), width="stretch")
caption_by_zone(channels, "LearnAIHow",
                f"Multi-select: shares do not sum to 100%. Sorted by {first}. Hover a dot for its n.")

st.divider()

# ---------------------------------------------------------------- 3. why they avoid AI
st.subheader("3. What holds back the respondents who avoid AI?")
st.markdown("*“Do you try to avoid using AI tools or agents at work or school?”*, among respondents who "
            "gave a reason (those who answered *“I do not avoid using AI”* are left out).")
reasons = skills.reasons_among_avoiders(df_zones, "Zone", list(colors))
order = skills.order_by_group(reasons, first)
fig = ui.grouped_bars(reasons, "answer", "share", "group", order, colors)
st.plotly_chart(ui.style(fig, height=420, x_title="Share of respondents who avoid AI (%)"), width="stretch")
n_zone = reasons.groupby("group")["n"].first().reindex(list(colors)).fillna(0).astype(int)
ui.small_group_warning(n_zone.to_dict())
st.caption(
    pop.caption(skills.avoiders(df_zones), who + ", who avoid AI", "AIAvoid")
    + " (" + ", ".join(f"{z} {n:,}" for z, n in n_zone.items()) + "). Shares sum to 100% within each zone."
)
lack = reasons[reasons.answer == "Difficulty or lack of training"].set_index("group")["share"]
st.markdown("**“Difficulty or lack of training”** is given by " + ", ".join(
    f"{z} **{lack.get(z, 0):.0%}**" for z in colors) + " of the respondents who avoid AI: "
    "the other answers are concerns (skills, ethics, environment, privacy), which employer training "
    "and responsible-use guidance can address.")

st.divider()

# ---------------------------------------------------------------- 4. by experience
st.subheader("4. How does it change with experience?")
INDICATORS = {
    "Learned AI at work": ("LearnAI", skills.LEARNED_AT_WORK),
    "Avoid AI (any reason)": ("AIAvoid", skills.AVOID_REASONS),
    "Favorable to AI": ("AISentiment", skills.FAVORABLE),
}
choice = st.radio("Indicator", list(INDICATORS), horizontal=True, key="skills_indicator")
column, positive = INDICATORS[choice]
shown_bands = bands or skills.EXPERIENCE_BANDS
by_band = skills.share_by_band(df_zones, column, positive, "Zone", list(colors), bands=shown_bands)

fig = go.Figure()
for z, col in colors.items():
    part = by_band[by_band.group == z]
    fig.add_trace(go.Scatter(
        x=part["band"], y=part["share"] * 100, name=z, mode="lines+markers",
        line=dict(color=col, width=2), marker=dict(size=9),
        customdata=part[["n"]].values,
        hovertemplate=f"<b>%{{x}}</b><br>{z}: %{{y:.1f}}%<br>n = %{{customdata[0]:,}} respondents<extra></extra>",
    ))
fig.update_yaxes(ticksuffix="%", rangemode="tozero")
st.plotly_chart(ui.style(fig, height=360, x_title="Years of professional experience",
                         y_title=f"{choice} (% of respondents who answered)"), width="stretch")
ui.small_group_warning({f"{r.group}, {r.band}": int(r.n) for r in by_band.itertuples()})
answered_both = df_zones[df_zones["Experience"].notna()]
st.caption(
    pop.caption(pop.answered(answered_both, column), who + ", with professional experience (WorkExp)", column)
    + f". Counted as “{choice}”: {', '.join(positive)}. Respondents without an answer to WorkExp are left out. "
    "Hover a point for its n."
)

st.divider()

# ---------------------------------------------------------------- 5. learning vs attitude
st.subheader("5. Are respondents who learned AI more favorable to it?")
st.markdown("Share *favorable* to AI (very or somewhat), by answer to the learning question. "
            "Only respondents who answered both questions are counted.")
fav = skills.favorable_by_learning(df_zones, "Zone", list(colors))
fig = ui.dot_plot(fav, y="answer", x="share", color="group", order=skills.LEARN_ORDER, colors=colors)
st.plotly_chart(ui.style(fig, height=300, x_title="Favorable to AI (% of respondents)"), width="stretch")
ui.small_group_warning({f"{r.group}, {r.answer}": int(r.n) for r in fav.itertuples()})
both = df_zones[df_zones["LearnAI"].notna() & df_zones["AISentiment"].notna()]
st.caption(
    pop.caption(both, who + ", who answered LearnAI and AISentiment")
    + ". Hover a dot for its n. This is an association, not a cause: respondents who like AI may also "
    "be the ones who chose to learn it."
)

with st.expander("Data tables"):
    st.dataframe(learn.assign(share=lambda t: (t.share * 100).round(1)), hide_index=True, width="stretch")
    st.dataframe(reasons.assign(share=lambda t: (t.share * 100).round(1)), hide_index=True, width="stretch")
    st.dataframe(by_band.assign(share=lambda t: (t.share * 100).round(1)), hide_index=True, width="stretch")
