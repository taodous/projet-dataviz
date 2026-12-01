"""Axis 1: Adoption and usage.

Question for Numeum: Who uses AI at work, which tools, and how often?

Survey columns used:
    UsesAI        Yes / No, derived from AISelect in data.add_uses_ai()
    AISelect      kinds of AI tools used at work (multi-select)
    AIFreq_1..4   how often each kind of tool is used (Daily / Weekly / Monthly or Infrequent)
    AIDaily       share of the workday spent with AI (asked to daily users only)
    AIToolCount   number of distinct AI tools used in a typical week (free number)
    AICodeAgentHaveWorkedWith, LLMHaveWorkedWith   named coding agents and model vendors (multi-select)

Every function is pure pandas: DataFrame in, DataFrame (or number) out.
No Streamlit import here; the page app/pages/1_Adoption_and_usage.py draws the results.
All shares are computed among the respondents who answered the question shown
(missing answers excluded, see population.MISSING_RULE).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from so_ai.analysis import answer_shares, answer_shares_by_group, share_of
from so_ai.data import NO_AI_ANSWER
from so_ai import population as pop
from so_ai.population import ZONES

# ---------------------------------------------------------------- answer scales
# Kinds of AI tools (AISelect). Each kind has its own frequency column AIFreq_<i>
# (mapping read in survey_results_schema.csv, column "sub").
TOOL_KINDS = {
    "AI coding assistants or coding agents": "AIFreq_1",
    "General-purpose AI chat tools": "AIFreq_2",
    "AI agents or automated workflows": "AIFreq_3",
    "Internal AI tools built by my company": "AIFreq_4",
}
FREQ_ORDER = ["Daily", "Weekly", "Monthly or Infrequent"]
FREQ_COLUMNS = list(TOOL_KINDS.values())

DAILY_TIME_ORDER = [
    "<1 hour and not every day",
    "<1 hour every day",
    "1-2 hours/day",
    "2-4 hours/day",
    "4+ hours/day",
]

# AIToolCount is typed freely: answers above this value are treated as invalid
# (a few respondents typed 10^15) and excluded, like a missing answer.
MAX_TOOL_COUNT = 50
TOOL_COUNT_BINS = [-0.5, 0.5, 1.5, 2.5, 3.5, 5.5, 10.5, MAX_TOOL_COUNT + 0.5]
TOOL_COUNT_ORDER = ["0", "1", "2", "3", "4-5", "6-10", "11-50"]

# Named products (multi-select "have worked with" questions) the reader can rank.
PRODUCT_QUESTIONS = {
    "Coding agents and assistants": "AICodeAgentHaveWorkedWith",
    "LLM model vendors": "LLMHaveWorkedWith",
}

# ---------------------------------------------------------------- comparison groups
EXPERIENCE_ORDER = ["0-2 years", "3-5 years", "6-10 years", "11-20 years", "More than 20 years"]
ORG_SIZE_ORDER = ["Freelancer / sole proprietor", "Fewer than 100", "100 to 999", "1,000 or more"]
ORG_SIZE_MAP = {
    "Just me - I am a freelancer, sole proprietor, etc.": "Freelancer / sole proprietor",
    "Less than 20 employees": "Fewer than 100",
    "20 to 99 employees": "Fewer than 100",
    "100 to 499 employees": "100 to 999",
    "500 to 999 employees": "100 to 999",
    "1,000 to 4,999 employees": "1,000 or more",
    "5,000 to 9,999 employees": "1,000 or more",
    "10,000 or more employees": "1,000 or more",
    # "I don't know" is left out of the groups (mapped to missing).
}
ROLE_ORDER = [
    "Individual contributor",
    "Individual contributor in a senior or staff-level role",
    "Both people manager and individual contributor",
    "People manager",
]


@dataclass(frozen=True)
class Grouping:
    """A way to split respondents into groups to compare."""

    label: str          # shown in the "Compare by" selector
    column: str         # survey column the groups come from
    order: list         # display order of the groups


GROUPINGS = {
    "zone": Grouping("Zone of residence", "Zone", ZONES),
    "experience": Grouping("Professional experience", "WorkExp", EXPERIENCE_ORDER),
    "org_size": Grouping("Size of the organisation", "OrgSize", ORG_SIZE_ORDER),
    "role": Grouping("Role (contributor or manager)", "ICorPM", ROLE_ORDER),
}


def experience_band(years: pd.Series) -> pd.Series:
    """Bin WorkExp (years of professional experience) into readable bands."""
    bands = pd.cut(years, bins=[-0.5, 2.5, 5.5, 10.5, 20.5, np.inf], labels=EXPERIENCE_ORDER)
    return bands.astype("object").where(bands.notna(), None)


# Geographic scope used when the comparison is not by zone (e.g. experience bands in France).
SCOPES = {
    "France": [pop.FRANCE],
    "EU (excl. France)": [pop.EU_EXCL_FR],
    "France + rest of the EU": [pop.FRANCE, pop.EU_EXCL_FR],
    "All respondents with a country": pop.ZONES,
}


def restrict_scope(df: pd.DataFrame, scope: str) -> pd.DataFrame:
    """Keep the respondents living in the zones of `scope` (see SCOPES)."""
    return df[df["Zone"].isin(SCOPES[scope])]


def add_group(df: pd.DataFrame, by: str) -> tuple[pd.DataFrame, list[str]]:
    """Return (copy of df with a `Group` column, ordered list of groups).

    Respondents without a group (missing answer, "I don't know") get a missing Group
    and are left out of the comparisons.
    """
    grouping = GROUPINGS[by]
    out = df.copy()
    if by == "experience":
        out["Group"] = experience_band(out["WorkExp"])
    elif by == "org_size":
        out["Group"] = out["OrgSize"].map(ORG_SIZE_MAP)
    else:
        out["Group"] = out[grouping.column].where(out[grouping.column].isin(grouping.order))
    return out, list(grouping.order)


# ---------------------------------------------------------------- derived columns
def add_daily_user(df: pd.DataFrame) -> pd.DataFrame:
    """Add DailyUser: "Yes" if at least one kind of AI tool is used daily, "No" otherwise.

    Missing when the respondent answered none of the AIFreq_1..4 questions (they were
    asked only of AI users, so non-users stay missing).
    """
    out = df.copy()
    freqs = out[FREQ_COLUMNS]
    answered_any = freqs.notna().any(axis=1)
    daily = (freqs == "Daily").any(axis=1)
    out["DailyUser"] = pd.Series(pd.NA, index=out.index, dtype="object")
    out.loc[answered_any & daily, "DailyUser"] = "Yes"
    out.loc[answered_any & ~daily, "DailyUser"] = "No"
    return out


def clean_tool_count(series: pd.Series) -> pd.Series:
    """AIToolCount with implausible answers (above MAX_TOOL_COUNT, or negative) set to missing."""
    values = pd.to_numeric(series, errors="coerce")
    return values.where((values >= 0) & (values <= MAX_TOOL_COUNT))


def add_tool_count_band(df: pd.DataFrame) -> pd.DataFrame:
    """Add ToolCountBand: AIToolCount binned into TOOL_COUNT_ORDER (missing if invalid)."""
    out = df.copy()
    bands = pd.cut(clean_tool_count(out["AIToolCount"]), bins=TOOL_COUNT_BINS, labels=TOOL_COUNT_ORDER)
    out["ToolCountBand"] = bands.astype("object").where(bands.notna(), None)
    return out


def prepare(df: pd.DataFrame, by: str) -> tuple[pd.DataFrame, list[str]]:
    """All derived columns of this axis plus the comparison Group. Called once per page run."""
    out, groups = add_group(df, by)
    out = add_daily_user(out)
    out = add_tool_count_band(out)
    return out, groups


# ---------------------------------------------------------------- aggregations
def summary_by_group(df: pd.DataFrame, groups: list[str]) -> pd.DataFrame:
    """Headline figures per group.

    Columns: group, uses_ai, n_uses_ai, daily, n_daily, median_tools, n_tools.
      uses_ai       share of respondents who use at least one AI tool at work (UsesAI)
      daily         share of AI users who use at least one kind of tool daily (DailyUser)
      median_tools  median number of AI tools used in a typical week (valid AIToolCount)
    Each figure comes with its own n (respondents who answered that question).
    """
    rows = []
    for g in groups:
        part = df[df["Group"] == g]
        uses, n_uses = share_of(part, "UsesAI", ["Yes"])
        daily, n_daily = share_of(part, "DailyUser", ["Yes"])
        tools = clean_tool_count(part["AIToolCount"]).dropna()
        rows.append({
            "group": g,
            "uses_ai": uses, "n_uses_ai": n_uses,
            "daily": daily, "n_daily": n_daily,
            "median_tools": float(tools.median()) if len(tools) else float("nan"),
            "n_tools": int(len(tools)),
        })
    return pd.DataFrame(rows)


def tool_kinds_by_group(df: pd.DataFrame, groups: list[str], users_only: bool = False) -> pd.DataFrame:
    """Share of respondents using each kind of AI tool, per group (AISelect, multi-select).

    users_only=False: denominator = all who answered AISelect (non-users included).
    users_only=True:  denominator = AI users only (UsesAI == "Yes").
    The "I don't use AI tools" answer is not shown as a row. Shares do not sum to 100%.
    """
    data = df[df["UsesAI"] == "Yes"] if users_only else df
    out = answer_shares_by_group(data, "AISelect", "Group", multi=True,
                                 order=list(TOOL_KINDS), groups=groups)
    return out[out["answer"] != NO_AI_ANSWER].reset_index(drop=True)


def frequency_by_group(df: pd.DataFrame, tool_kind: str, groups: list[str]) -> pd.DataFrame:
    """How often one kind of AI tool is used, per group (single choice, sums to 100%).

    Asked of the respondents who use that kind of tool.
    """
    column = TOOL_KINDS[tool_kind]
    return answer_shares_by_group(df, column, "Group", order=FREQ_ORDER, groups=groups)


def daily_time_by_group(df: pd.DataFrame, groups: list[str]) -> pd.DataFrame:
    """Share of the workday spent with AI, per group (AIDaily, asked of daily users)."""
    return answer_shares_by_group(df, "AIDaily", "Group", order=DAILY_TIME_ORDER, groups=groups)


def tool_count_by_group(df: pd.DataFrame, groups: list[str]) -> pd.DataFrame:
    """Number of distinct AI tools used in a typical week, binned, per group."""
    return answer_shares_by_group(df, "ToolCountBand", "Group", order=TOOL_COUNT_ORDER, groups=groups)


def top_products(df: pd.DataFrame, column: str, top: int = 10) -> list[str]:
    """The `top` most cited answers of a multi-select column in the whole df (all groups)."""
    return answer_shares(df, column, multi=True).head(top)["answer"].tolist()


def products_by_group(df: pd.DataFrame, column: str, groups: list[str], top: int = 10) -> pd.DataFrame:
    """Share of respondents who used each of the `top` products, per group (multi-select).

    The top list is computed on all the groups together so every group shows the same rows.
    Denominator: respondents of the group who answered the question.
    """
    in_groups = df[df["Group"].isin(groups)]
    order = top_products(in_groups, column, top)
    return answer_shares_by_group(in_groups, column, "Group", multi=True, order=order, groups=groups)


def gap_pp(table: pd.DataFrame, value: str, a: str, b: str) -> float:
    """Difference in percentage points between groups a and b in a summary table."""
    rows = table.set_index("group")[value]
    return float((rows[a] - rows[b]) * 100)
