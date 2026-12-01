"""Axis 3: Productivity by task.

Question for Numeum: For which development tasks does AI help, and for which does it not?

Survey columns used (asked to respondents who use AI at work):
    AIImpact_1..7   how useful AI has proven for each task (usefulness)
    AISat_1..7      how AI changed the respondent's satisfaction with each task (satisfaction)
    AIWorkCurrentlyUse / AIWorkExpectMore / AIWorkExpectLess
                    19 workflow steps (multi-select, separated by ";"): steps done with AI
                    today, steps expected to use AI more / less next year
    Zone, WorkExp, OrgSize   comparison groups

Method (same rules as the rest of the app):
    - Missing answers are excluded from the denominator.
    - "Not applicable" (usefulness) is excluded too: shares read
      "among the respondents who rated the task".
    - Positive answer = "Useful" or "Very useful" / "Somewhat improved" or "Greatly improved".
    - Workflow: n = respondents who answered at least one of the 3 AIWork* columns;
      each respondent counts once per step.
Every function returns the n behind each share.

Pure pandas: DataFrame in, DataFrame (or number) out. No Streamlit import here;
the page app/pages/3_Productivity_by_task.py draws the results.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from so_ai import population as pop
from so_ai.analysis import split_multiselect

# ---------------------------------------------------------------- the 7 tasks
# Same 7 tasks, same numbers, for AIImpact_<i> and AISat_<i> (survey_results_schema.csv, "sub").
TASKS = {
    1: "Design",
    2: "Implementation",
    3: "Review",
    4: "Debugging/refactoring",
    5: "Documentation",
    6: "Architecture exploration",
    7: "Communication",
}


# ---------------------------------------------------------------- the 2 measures
@dataclass(frozen=True)
class Measure:
    """One per-task question of the survey (usefulness or satisfaction)."""

    label: str            # shown in the selector and on the charts
    prefix: str           # column prefix: prefix + task number, e.g. "AIImpact_2"
    order: list           # answers kept, from most negative to most positive
    positive: list        # answers counted as positive
    excluded: list        # answers left out of the denominator (like missing answers)

    def column(self, task: int) -> str:
        return f"{self.prefix}{task}"


MEASURES = {
    "usefulness": Measure(
        label="Usefulness of AI",
        prefix="AIImpact_",
        order=["More impractical than useful, not useful", "No strong opinion", "Useful", "Very useful"],
        positive=["Useful", "Very useful"],
        excluded=["Not applicable"],
    ),
    "satisfaction": Measure(
        label="Satisfaction with the task",
        prefix="AISat_",
        order=["Greatly decreased", "Somewhat decreased", "No change", "Somewhat improved", "Greatly improved"],
        positive=["Somewhat improved", "Greatly improved"],
        excluded=[],
    ),
}

# ---------------------------------------------------------------- comparison groups
EXPERIENCE_ORDER = ["Less than 5 years", "5-9 years", "10-19 years", "20 years or more"]
ORG_SIZE_ORDER = ["Freelancer or fewer than 20", "20 to 499", "500 to 4,999", "5,000 or more"]
ORG_SIZE_MAP = {
    "Just me - I am a freelancer, sole proprietor, etc.": "Freelancer or fewer than 20",
    "Less than 20 employees": "Freelancer or fewer than 20",
    "20 to 99 employees": "20 to 499",
    "100 to 499 employees": "20 to 499",
    "500 to 999 employees": "500 to 4,999",
    "1,000 to 4,999 employees": "500 to 4,999",
    "5,000 to 9,999 employees": "5,000 or more",
    "10,000 or more employees": "5,000 or more",
    # "I don't know" is not in the map, so it becomes missing (left out of the groups).
}

# key -> (label in the selector, column created by add_groups(), display order)
GROUPINGS = {
    "zone": ("Zone of residence", "Zone", pop.ZONES),
    "experience": ("Professional experience", "ExperienceBand", EXPERIENCE_ORDER),
    "org_size": ("Size of the organisation", "OrgSizeBand", ORG_SIZE_ORDER),
}

# Geography used when the comparison is not by zone (the "population" filter of the page).
POPULATIONS = {
    "France": [pop.FRANCE],
    "EU (excl. France)": [pop.EU_EXCL_FR],
    "France + rest of the EU": [pop.FRANCE, pop.EU_EXCL_FR],
    "All respondents with a country": pop.ZONES,
}

# Workflow question: one multi-select column per answer of the matrix.
WORKFLOW_COLUMNS = {
    "now": "AIWorkCurrentlyUse",
    "more": "AIWorkExpectMore",
    "less": "AIWorkExpectLess",
}


def add_groups(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of df with the comparison columns ExperienceBand and OrgSizeBand.

    WorkExp (years) -> <5, 5-9, 10-19, 20+ years. OrgSize -> 4 bands, "I don't know" -> missing.
    Zone already exists (added by data.clean()).
    """
    out = df.copy()
    # right=False: 5 years falls in "5-9 years", 20 years in "20 years or more".
    bands = pd.cut(out["WorkExp"], bins=[0, 5, 10, 20, np.inf], labels=EXPERIENCE_ORDER, right=False)
    out["ExperienceBand"] = bands.astype("object").where(bands.notna(), None)
    out["OrgSizeBand"] = out["OrgSize"].map(ORG_SIZE_MAP)
    return out


def restrict_population(df: pd.DataFrame, population: str) -> pd.DataFrame:
    """Keep the respondents living in the zones of `population` (see POPULATIONS)."""
    return df[df["Zone"].isin(POPULATIONS[population])]


# ---------------------------------------------------------------- per-task answers
def _rated(df: pd.DataFrame, measure: Measure, task: int) -> pd.Series:
    """Answers to one task, without missing and excluded answers ("Not applicable")."""
    answers = df[measure.column(task)].dropna()
    return answers[~answers.isin(measure.excluded)]


def rated_any(df: pd.DataFrame, *measures: str) -> pd.DataFrame:
    """Respondents who rated at least one task on one of `measures` (for captions: who is behind n)."""
    mask = pd.Series(False, index=df.index)
    for measure in measures:
        m = MEASURES[measure]
        for task in TASKS:
            col = df[m.column(task)]
            mask |= col.notna() & ~col.isin(m.excluded)
    return df[mask]


def answers_by_task(df: pd.DataFrame, measure: str) -> pd.DataFrame:
    """Distribution of the answers for each task.

    Returns columns: task, answer, count, n, share (0-1).
    n = respondents who rated the task (missing and "Not applicable" excluded);
    the shares of one task sum to 1.
    """
    m = MEASURES[measure]
    rows = []
    for task, name in TASKS.items():
        answers = _rated(df, m, task)
        n = len(answers)
        counts = answers.value_counts()
        for answer in m.order:
            count = int(counts.get(answer, 0))
            rows.append({"task": name, "answer": answer, "count": count, "n": n,
                         "share": count / n if n else np.nan})
    return pd.DataFrame(rows)


def positive_share_by_task(df: pd.DataFrame, measure: str, group_col: str | None = None,
                           groups: list[str] | None = None) -> pd.DataFrame:
    """Share of positive answers for each task, overall or inside each group.

    Returns columns: task, group, positive (count), n, share (0-1).
    Without group_col, `group` is "All". With group_col, one row per (task, group);
    `groups` gives the groups to keep and their order.
    """
    m = MEASURES[measure]
    if group_col is None:
        parts = [("All", df)]
    else:
        names = groups if groups is not None else sorted(df[group_col].dropna().unique())
        parts = [(g, df[df[group_col] == g]) for g in names]
    rows = []
    for task, name in TASKS.items():
        for g, part in parts:
            answers = _rated(part, m, task)
            n = len(answers)
            positive = int(answers.isin(m.positive).sum())
            rows.append({"task": name, "group": g, "positive": positive, "n": n,
                         "share": positive / n if n else np.nan})
    return pd.DataFrame(rows)


def task_order(table: pd.DataFrame, group: str | None = None) -> list[str]:
    """Tasks sorted from the highest to the lowest share.

    `table` is a positive_share_by_task() result. With several groups, sort by the
    share of `group` (e.g. France); without it, by the mean share across groups.
    """
    rows = table if group is None else table[table["group"] == group]
    return rows.groupby("task")["share"].mean().sort_values(ascending=False).index.tolist()


def usefulness_vs_satisfaction(df: pd.DataFrame) -> pd.DataFrame:
    """Positive share of usefulness and of satisfaction for each task, side by side.

    Returns columns: task, usefulness, n_usefulness, satisfaction, n_satisfaction,
    gap_pp (satisfaction minus usefulness, in percentage points).
    """
    use = positive_share_by_task(df, "usefulness").set_index("task")
    sat = positive_share_by_task(df, "satisfaction").set_index("task")
    out = pd.DataFrame({
        "usefulness": use["share"], "n_usefulness": use["n"],
        "satisfaction": sat["share"], "n_satisfaction": sat["n"],
    }).reset_index()
    out["gap_pp"] = (out["satisfaction"] - out["usefulness"]) * 100
    return out


def gap_by_task(table: pd.DataFrame, a: str, b: str) -> pd.DataFrame:
    """Gap between groups a and b for each task, in percentage points (a minus b).

    `table` is a positive_share_by_task() result with both groups.
    Returns columns: task, share_a, n_a, share_b, n_b, gap_pp.
    """
    wide_share = table.pivot(index="task", columns="group", values="share")
    wide_n = table.pivot(index="task", columns="group", values="n")
    out = pd.DataFrame({
        "share_a": wide_share[a], "n_a": wide_n[a],
        "share_b": wide_share[b], "n_b": wide_n[b],
    })
    out["gap_pp"] = (out["share_a"] - out["share_b"]) * 100
    return out.reindex(list(TASKS.values())).reset_index()


# ---------------------------------------------------------------- workflow steps
def answered_workflow(df: pd.DataFrame) -> pd.DataFrame:
    """Respondents who answered at least one of the 3 AIWork* columns (the n of the workflow chart)."""
    return df[df[list(WORKFLOW_COLUMNS.values())].notna().any(axis=1)]


def workflow_now_vs_next(df: pd.DataFrame) -> pd.DataFrame:
    """For each of the 19 workflow steps: share using AI today, expecting more, expecting less.

    n = respondents who answered at least one of the 3 AIWork* columns (same n for every step).
    Each respondent counts once per step and per column (multi-select split on ";").
    Returns columns: step, now, more, less (counts), n, now_share, more_share, less_share,
    sorted by now_share (highest first). Shares do not sum to 100%.
    """
    answered = answered_workflow(df)
    n = len(answered)
    counts = {}
    for key, col in WORKFLOW_COLUMNS.items():
        pairs = split_multiselect(answered[col])
        # Index = respondent's row label: drop duplicates so a respondent counts once per step.
        pairs = pd.DataFrame({"respondent": pairs.index, "step": pairs.values}).drop_duplicates()
        counts[key] = pairs["step"].value_counts()
    out = pd.DataFrame(counts).fillna(0).astype(int).rename_axis("step").reset_index()
    out["n"] = n
    for key in WORKFLOW_COLUMNS:
        out[f"{key}_share"] = out[key] / n if n else np.nan
    return out.sort_values(["now_share", "step"], ascending=[False, True], ignore_index=True)


# ---------------------------------------------------------------- conclusions
def key_figures(df: pd.DataFrame, a: str = pop.FRANCE, b: str = pop.EU_EXCL_FR) -> dict:
    """Numbers behind the conclusions of the page, computed from the data.

    Compares zone `a` (France) with zone `b` (rest of the EU) on usefulness.
    Returns a dict with: best and worst task in `a` (name, share, n), its 3 best tasks, the largest
    absolute gap a - b across tasks (task, gap_pp), the number of tasks where
    satisfaction is below usefulness in `a`, and the step `a` most expects to use AI more for.
    """
    table = positive_share_by_task(df, "usefulness", "Zone", [a, b])
    in_a = table[table["group"] == a].dropna(subset=["share"]).sort_values("share", ascending=False)
    gaps = gap_by_task(table, a, b).dropna(subset=["gap_pp"])
    largest = gaps.loc[gaps["gap_pp"].abs().idxmax()] if len(gaps) else None
    uvs = usefulness_vs_satisfaction(df[df["Zone"] == a]).dropna(subset=["gap_pp"])
    flow = workflow_now_vs_next(df[df["Zone"] == a])
    top_more = flow.sort_values("more_share", ascending=False).iloc[0] if len(flow) else None
    return {
        "best": in_a.iloc[0].to_dict() if len(in_a) else None,
        "worst": in_a.iloc[-1].to_dict() if len(in_a) else None,
        "top_tasks": in_a["task"].head(3).tolist(),
        "largest_gap": None if largest is None else {"task": largest["task"], "gap_pp": float(largest["gap_pp"])},
        "sat_below_use": int((uvs["gap_pp"] < 0).sum()),
        "n_tasks_compared": int(len(uvs)),
        "top_expect_more": None if top_more is None else {
            "step": top_more["step"], "share": float(top_more["more_share"]), "n": int(top_more["n"])},
    }
