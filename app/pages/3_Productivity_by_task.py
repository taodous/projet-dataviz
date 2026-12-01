"""Axis 3: Productivity by task (interface only; analysis in src/so_ai/axes/productivity.py).

Question for Numeum: For which development tasks does AI help, and for which does it not?

Page layout:
    sidebar     shared population filters (components.sidebar_filters)
    top         axis filters: population (zone), measure, compare by, number of workflow steps
    section 1   answers for each of the 7 tasks, sorted        (AIImpact_1..7 or AISat_1..7)
    section 2   positive share by task and group + France/EU gap
    section 3   usefulness vs satisfaction, with the diagonal  (AIImpact and AISat)
    section 4   workflow steps: AI today vs next year          (AIWorkCurrentlyUse / ExpectMore / ExpectLess)
    section 5   what it means for Numeum (sentences built from pr.key_figures())
Every figure has a population caption with its computed n.
"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import components as ui
from so_ai import population as pop
from so_ai.axes import productivity as pr

st.set_page_config(page_title="Productivity by task | SO Survey 2026", layout="wide")

df_all = ui.get_survey()
filters = ui.sidebar_filters(df_all)
df_filtered = pr.add_groups(pop.apply_filters(df_all, filters))

ui.axis_header("Axis 3: Productivity by task", owner="Sacha Vucetic",
               question="For which development tasks does AI help, and for which does it not?")
st.caption("These questions were asked to respondents who use AI at work. " + pop.MISSING_RULE +
           " For usefulness, \"Not applicable\" is left out too: shares read \"among the "
           "respondents who rated the task\".")

# ---------------------------------------------------------------- colours
# Ordered blues for ordered groups (experience, organisation size); zones keep their own colours.
BLUES = ["#93bcec", "#5f9be0", "#2f78cf", "#123f78"]
# Answer scales: negative answers orange, neutral grey, positive answers blue (diverging).
ANSWER_COLORS = {
    "More impractical than useful, not useful": "#e0632a",
    "No strong opinion": "#c8c8c8",
    "Useful": "#93bcec",
    "Very useful": "#2f78cf",
    "Greatly decreased": "#e0632a",
    "Somewhat decreased": "#f4a582",
    "No change": "#c8c8c8",
    "Somewhat improved": "#93bcec",
    "Greatly improved": "#2f78cf",
}
# Workflow chart: 3 series (checked with the colour-blindness validator of the dataviz skill).
WORKFLOW_COLORS = {"Use AI today": "#2f78cf", "Expect to use AI more": "#00a37a",
                   "Expect to use AI less": "#e0632a"}

# ---------------------------------------------------------------- axis filters
st.markdown("#### Explore")
c1, c2, c3, c4 = st.columns(4)
population = c1.selectbox(
    "Population", list(pr.POPULATIONS), key="productivity_population",
    help="Zone of residence used by every chart, except when comparing by zone in chart 2.",
)
measure = c2.selectbox(
    "Measure", list(pr.MEASURES), key="productivity_measure",
    format_func=lambda k: pr.MEASURES[k].label,
    help="Usefulness: how useful AI has proven for the task (AIImpact). "
         "Satisfaction: how AI changed the respondent's satisfaction with the task (AISat).",
)
by = c3.selectbox(
    "Compare by", list(pr.GROUPINGS), key="productivity_by",
    format_func=lambda k: pr.GROUPINGS[k][0], help="Groups shown in chart 2.",
)
n_steps = c4.slider("Workflow steps shown", 5, 19, 10, key="productivity_steps",
                    help="Number of workflow steps in chart 4, the most used today first.")

m = pr.MEASURES[measure]
df = pr.restrict_population(df_filtered, population)       # respondents of the chosen zone(s)
# Sidebar filters for the captions, e.g. ", employment: Employed"; empty when there is none.
described = pop.describe_filters(filters)
sidebar_text = "" if described == "all respondents" else f", {described}"
who = f"respondents living in {population}{sidebar_text}"

if pr.rated_any(df, measure).empty:
    st.warning("No respondent in this population rated the tasks. Widen the filters.")
    st.stop()


def task_caption(data: pd.DataFrame, population_text: str, measures: tuple, note: str = "") -> None:
    """Population caption: n = respondents who rated at least one task on `measures`."""
    rated = pr.rated_any(data, *measures)
    columns = " and ".join(f"{pr.MEASURES[k].prefix}1..7" for k in measures)
    text = pop.caption(rated, f"{population_text}, who rated at least one task ({columns})")
    st.caption(f"{text}. {note}".strip())


# ---------------------------------------------------------------- 1. answers by task
st.divider()
st.subheader(f"1. {m.label}: answers for each task")
st.markdown("Tasks are sorted by their share of positive answers (top = AI helps the most).")

answers = pr.answers_by_task(df, measure)
positive = pr.positive_share_by_task(df, measure)
order = pr.task_order(positive)

fig = go.Figure()
for answer in m.order:                       # most negative first, so it sits on the left
    part = answers[answers["answer"] == answer].set_index("task").reindex(order).reset_index()
    fig.add_trace(go.Bar(
        y=part["task"], x=part["share"] * 100, name=answer, orientation="h",
        marker=dict(color=ANSWER_COLORS[answer], line=dict(color="white", width=2)),
        customdata=part[["count", "n"]].values,
        hovertemplate=f"<b>%{{y}}</b><br>{answer}: %{{x:.1f}}%"
                      "<br>%{customdata[0]:,} of %{customdata[1]:,} respondents<extra></extra>",
    ))
# Legend in the same order as the segments (Plotly reverses it for stacked bars by default).
fig.update_layout(barmode="stack", bargap=0.3, legend_traceorder="normal")
fig.update_yaxes(categoryorder="array", categoryarray=list(reversed(order)))
fig.update_xaxes(ticksuffix="%", range=[0, 100])
st.plotly_chart(ui.style(fig, height=420, x_title="Share of the respondents who rated the task"),
                use_container_width=True)
n_per_task = positive.set_index("task")["n"].reindex(order)
ui.small_group_warning(n_per_task.to_dict())
task_caption(df, who, (measure,),
             note="n per task: " + ", ".join(f"{t} {n:,}" for t, n in n_per_task.items()) + ".")

# ---------------------------------------------------------------- 2. by group + France/EU gap
st.divider()
label, group_col, groups = pr.GROUPINGS[by]
st.subheader(f"2. Positive answers by task and {label.lower()}")
st.markdown(f"Share of **{' or '.join(m.positive)}** answers, by group.")

# Comparing by zone shows the 3 zones; otherwise the groups inside the chosen population.
base = df_filtered if by == "zone" else df
group_who = (f"respondents with a country{sidebar_text}" if by == "zone" else who) + f", by {label.lower()}"
by_group = pr.positive_share_by_task(base, measure, group_col, groups)
colors = ui.ZONE_COLORS if by == "zone" else dict(zip(groups, BLUES))

left, right = st.columns([3, 2])
with left:
    fig = ui.dot_plot(by_group, y="task", x="share", color="group",
                      order=pr.task_order(by_group, groups[0]), colors=colors)
    st.plotly_chart(ui.style(fig, height=420, x_title="Share of positive answers"),
                    use_container_width=True)
    # Smallest n of each group across tasks: warn if a group is under 30 on some task.
    n_by_group = by_group.groupby("group")["n"].min().reindex(groups).fillna(0).astype(int)
    ui.small_group_warning(n_by_group.to_dict())
    in_groups = base[base[group_col].isin(groups)]
    task_caption(in_groups, group_who, (measure,),
                 note="Smallest n per task: " + ", ".join(f"{g} {n:,}" for g, n in n_by_group.items()) + ".")

with right:
    # The France/EU gap is always computed on the zones, whatever the "compare by" choice.
    zones = pr.positive_share_by_task(df_filtered, measure, "Zone", [pop.FRANCE, pop.EU_EXCL_FR])
    gaps = pr.gap_by_task(zones, pop.FRANCE, pop.EU_EXCL_FR).set_index("task").reindex(order).reset_index()
    limit = max(10, gaps["gap_pp"].abs().max() + 2)
    fig = go.Figure(go.Bar(
        y=gaps["task"], x=gaps["gap_pp"], orientation="h",
        marker=dict(color=["#2f78cf" if g >= 0 else "#e0632a" for g in gaps["gap_pp"]], cornerradius=4),
        customdata=gaps[["share_a", "n_a", "share_b", "n_b"]].values,
        hovertemplate="<b>%{y}</b><br>Gap: %{x:+.1f} pts"
                      "<br>France: %{customdata[0]:.1%} (n = %{customdata[1]:,})"
                      "<br>EU excl. France: %{customdata[2]:.1%} (n = %{customdata[3]:,})<extra></extra>",
    ))
    fig.update_yaxes(categoryorder="array", categoryarray=list(reversed(order)))
    fig.update_xaxes(range=[-limit, limit], ticksuffix=" pts", zeroline=True, zerolinecolor="#9c9c9c")
    fig.update_layout(title=dict(text="Gap France minus rest of the EU<br><sup>blue: France higher, "
                                      "orange: rest of the EU higher</sup>", font=dict(size=14)))
    st.plotly_chart(ui.style(fig, height=420, x_title="Percentage points"), use_container_width=True)
    ui.small_group_warning({f"France, {t}": n for t, n in gaps.set_index("task")["n_a"].items()})
    task_caption(df_filtered[df_filtered["Zone"].isin([pop.FRANCE, pop.EU_EXCL_FR])],
                 f"respondents living in France or the rest of the EU{sidebar_text}", (measure,))

# ---------------------------------------------------------------- 3. usefulness vs satisfaction
st.divider()
st.subheader("3. Useful, but does it make the work more satisfying?")
st.markdown("Each dot is a task. Below the diagonal, fewer respondents say AI improved their "
            "satisfaction with the task than say AI is useful for it.")

uvs = pr.usefulness_vs_satisfaction(df).dropna(subset=["usefulness", "satisfaction"])
x, y = uvs["usefulness"] * 100, uvs["satisfaction"] * 100
# Axes zoomed on the data (rounded to 10) so close tasks stay apart; the diagonal spans them.
low = max(0, min(x.min(), y.min()) // 10 * 10 - 10)
high = min(100, max(x.max(), y.max()) // 10 * 10 + 10)
# Labels go right of the dot, or left when a task further right has nearly the same
# satisfaction (less than 3 points apart), so two labels do not overlap.
positions = ["middle left" if ((y - yi).abs().lt(3) & x.gt(xi)).any() else "middle right"
             for xi, yi in zip(x, y)]
fig = go.Figure()
fig.add_trace(go.Scatter(x=[low, high], y=[low, high], mode="lines", hoverinfo="skip", showlegend=False,
                         line=dict(color="#9c9c9c", width=1, dash="dash")))
fig.add_trace(go.Scatter(
    x=x, y=y, mode="markers+text",
    text=uvs["task"], textposition=positions, textfont=dict(color=ui.TEXT, size=12),
    cliponaxis=False,                         # labels may run into the right margin
    marker=dict(size=12, color="#2f78cf", line=dict(color="white", width=2)), showlegend=False,
    customdata=uvs[["n_usefulness", "n_satisfaction"]].values,
    hovertemplate="<b>%{text}</b><br>Useful: %{x:.1f}% (n = %{customdata[0]:,})"
                  "<br>Satisfaction improved: %{y:.1f}% (n = %{customdata[1]:,})<extra></extra>",
))
fig.add_annotation(x=high, y=high, text="same share", showarrow=False, xanchor="left",
                   font=dict(color=ui.TEXT_SECONDARY, size=11))
fig.update_xaxes(range=[low, high], ticksuffix="%")
fig.update_yaxes(range=[low, high], ticksuffix="%")
fig = ui.style(fig, height=480, x_title="Find AI useful or very useful",
               y_title="Satisfaction somewhat or greatly improved")
fig.update_layout(margin=dict(r=180))         # room for the labels of the tasks on the right
st.plotly_chart(fig, use_container_width=True)
ui.small_group_warning({t: int(min(a, b)) for t, a, b in
                        uvs[["task", "n_usefulness", "n_satisfaction"]].itertuples(index=False)})
task_caption(df, who, ("usefulness", "satisfaction"))

# ---------------------------------------------------------------- 4. workflow today vs next year
st.divider()
st.subheader("4. Workflow steps: AI today, and next year")
st.markdown(f"The {n_steps} steps most done with AI today, with the share who expect to use AI "
            "more or less for them next year. Multi-select answers: shares do not sum to 100%.")

flow = pr.workflow_now_vs_next(df).head(n_steps)
if flow.empty:
    st.info("No respondent in this population answered the workflow question.")
else:
    long = pd.concat([
        flow[["step", f"{key}_share", key, "n"]].rename(columns={f"{key}_share": "share", key: "count"})
        .assign(series=series)
        for key, series in zip(pr.WORKFLOW_COLUMNS, WORKFLOW_COLORS)
    ])
    fig = ui.dot_plot(long, y="step", x="share", color="series", order=flow["step"].tolist(),
                      colors=WORKFLOW_COLORS, hover_n="n")
    st.plotly_chart(ui.style(fig, height=120 + 34 * n_steps, x_title="Share of respondents"),
                    use_container_width=True)
    answered = pr.answered_workflow(df)
    ui.small_group_warning({population: len(answered)})
    st.caption(pop.caption(answered, f"{who}, who answered at least one of AIWorkCurrentlyUse, "
                                     "AIWorkExpectMore, AIWorkExpectLess") +
               ". Each respondent counts once per step.")

# ---------------------------------------------------------------- 5. conclusions for Numeum
st.divider()
st.subheader("5. What it means for Numeum")
# Every number below comes from the data (pr.key_figures), with the sidebar filters applied.
k = pr.key_figures(df_filtered)
if k["best"] is None or k["largest_gap"] is None:
    st.info("Not enough respondents in France and the rest of the EU with these filters.")
else:
    best, worst, gap = k["best"], k["worst"], k["largest_gap"]
    close = abs(gap["gap_pp"]) < 5
    lines = [
        f"- **Where AI helps most:** among respondents in France who rated the task, "
        f"{best['share']:.0%} find AI useful for **{best['task']}** (n = {best['n']:,}); "
        f"the least is **{worst['task']}**, at {worst['share']:.0%} (n = {worst['n']:,}).",
        f"- **France vs the rest of the EU:** the largest gap on any task is "
        f"{gap['gap_pp']:+.1f} points ({gap['task']}). " + (
            "Respondents in France who use AI find it about as useful as their EU peers, so the "
            "French gap shown on the dashboard is one of adoption, not of usefulness."
            if close else
            "The usefulness itself differs between France and the rest of the EU on that task."),
        f"- **Useful is not the same as satisfying:** in France, the share reporting improved "
        f"satisfaction is below the share finding AI useful on {k['sat_below_use']} of "
        f"{k['n_tasks_compared']} tasks." + (
            " AI is judged useful more often than it makes the work more satisfying."
            if k["sat_below_use"] > k["n_tasks_compared"] / 2 else ""),
    ]
    if k["top_expect_more"] is not None:
        top = k["top_expect_more"]
        lines.append(f"- **Next year:** the step respondents in France most expect to hand more to AI is "
                     f"**{top['step'].lower()}** ({top['share']:.0%}, n = {top['n']:,}).")
    lines.append("- **Lever:** training and responsible-use guidance can start from the tasks where "
                 f"AI is already seen as useful in France ({', '.join(t.lower() for t in k['top_tasks'])}) "
                 f"rather than from those where respondents doubt it ({worst['task'].lower()}).")
    st.markdown("\n".join(lines))
    st.caption(f"{pop.SURVEY_NAME}, respondents living in France or the rest of the EU{sidebar_text}; "
               f"n are given in each sentence. {pop.VOLUNTEER_WARNING}")
