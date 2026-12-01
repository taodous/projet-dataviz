"""Axis 4: Employers and governance.

Question for Numeum: How do organisations frame, equip and measure AI use?

Main survey columns: AIUse, AITry, AIAdopt, AIToken, OrgSize, Industry, TechBudget.

Pure functions taking a DataFrame and returning a DataFrame or scalar metrics
(reuses so_ai.analysis and so_ai.population; no Streamlit import here).
"""

from __future__ import annotations

import pandas as pd

from so_ai.analysis import answer_shares_by_group, share_of
from so_ai.population import ZONES

# Columns analyzed in Axis 4
AXIS_COLUMNS = [
    "AIUse",
    "AITry",
    "AIAdopt",
    "AIToken",
    "OrgSize",
    "Industry",
    "TechBudget",
]

# Positive answer definitions for KPI summary cards (France vs Rest of EU)
GOVERNANCE_KPIS = [
    (
        "approved_tools_guidance",
        "Approved tools & guidance",
        "AIUse",
        ["My organization provides approved AI tools and guidance for how to use them"],
        False,
    ),
    (
        "active_ai_adoption",
        "Active deployment / piloting",
        "AIAdopt",
        [
            "Yes, we use AI in production",
            "Yes, we are actively piloting AI tools",
            "My organization has adopted AI tools across teams",
        ],
        True,
    ),
    (
        "structured_eval_try",
        "Structured testing / trials",
        "AITry",
        [
            "Yes, through an employer-sponsored pilot or evaluation",
            "Yes, at work",
        ],
        True,
    ),
    (
        "dedicated_tech_budget",
        "Dedicated AI / tech budget",
        "TechBudget",
        [
            "Yes, dedicated AI budget",
            "Yes, part of general IT/tech budget",
            "Yes",
        ],
        True,
    ),
]


def filter_organisation_scope(
    df: pd.DataFrame,
    org_sizes: list[str] | None = None,
    industries: list[str] | None = None,
) -> pd.DataFrame:
    """Filter respondents by organisation size and/or industry (axis-specific filters)."""
    mask = pd.Series(True, index=df.index)
    if org_sizes and "OrgSize" in df.columns:
        mask &= df["OrgSize"].isin(org_sizes)
    if industries and "Industry" in df.columns:
        mask &= df["Industry"].isin(industries)
    return df[mask]


def _detect_multiselect(df: pd.DataFrame, column: str) -> bool:
    """Return True if non-null values contain ';' multi-select separators."""
    if column not in df.columns:
        return False
    sample = df[column].dropna().astype(str).head(200)
    return bool(sample.str.contains(";", regex=False).any())


def governance_kpi_summary(
    df: pd.DataFrame,
    zones: list[str] = ZONES,
) -> pd.DataFrame:
    """Compute headline governance & framing shares per zone.

    Uses exact label match when available, falling back to keyword matching on
    non-null responses so schema wording variations remain resilient.
    Returns columns: key, label, column, zone, share, n.
    """
    rows = []
    keyword_fallbacks = {
        "approved_tools_guidance": ("approved", "guidance"),
        "active_ai_adoption": ("production", "adopted", "piloting", "using ai"),
        "structured_eval_try": ("work", "pilot", "team", "organization"),
        "dedicated_tech_budget": ("yes", "dedicated", "budget", "approved"),
    }

    for key, label, col, exact_positives, _ in GOVERNANCE_KPIS:
        if col not in df.columns:
            continue
        is_multi = _detect_multiselect(df, col)
        non_null = df[col].dropna().astype(str)
        # Check if exact labels exist in dataset; otherwise match positive keywords
        has_exact = non_null.isin(exact_positives).any()

        for zone in zones:
            sub = df[df["Zone"] == zone]
            if has_exact:
                share, n = share_of(sub, col, exact_positives, multi=is_multi)
            else:
                answers = sub[col].dropna().astype(str)
                n = int(len(answers))
                if n == 0:
                    share = float("nan")
                else:
                    kws = keyword_fallbacks.get(key, ())
                    lowered = answers.str.lower()
                    hit = lowered.apply(
                        lambda s: any(k in s for k in kws) and not s.startswith("no")
                    )
                    share = float(hit.mean())
            rows.append(
                {
                    "key": key,
                    "label": label,
                    "column": col,
                    "zone": zone,
                    "share": share,
                    "n": n,
                }
            )
    return pd.DataFrame(rows)


def framing_by_zone(
    df: pd.DataFrame,
    column: str = "AIUse",
    zones: list[str] = ZONES,
    top_n: int = 8,
) -> tuple[pd.DataFrame, list[str]]:
    """Distribution of answers for a framing/equipping/measuring column across zones.

    Returns (long_table, ordered_answers) where long_table has columns:
    group, answer, count, n, share.
    """
    if column not in df.columns:
        empty = pd.DataFrame(columns=["group", "answer", "count", "n", "share"])
        return empty, []

    is_multi = _detect_multiselect(df, column)
    table = answer_shares_by_group(df, column, "Zone", multi=is_multi, groups=zones)
    if table.empty:
        return table, []

    # Order answers by overall frequency across selected zones
    order = (
        table.groupby("answer", as_index=False)["count"]
        .sum()
        .sort_values("count", ascending=False)["answer"]
        .head(top_n)
        .tolist()
    )
    table = table[table["answer"].isin(order)].copy()
    return table, order


def governance_by_org_size(
    df: pd.DataFrame,
    column: str = "AIUse",
    zone_filter: str | None = None,
) -> tuple[pd.DataFrame, list[str]]:
    """Break down governance/tooling answers by company size (`OrgSize`).

    Returns (table, org_size_order) with columns: group (OrgSize), answer, count, n, share.
    """
    if column not in df.columns or "OrgSize" not in df.columns:
        empty = pd.DataFrame(columns=["group", "answer", "count", "n", "share"])
        return empty, []

    sub = df[df["Zone"] == zone_filter] if zone_filter else df
    sub = sub[sub["OrgSize"].notna() & sub[column].notna()]
    if sub.empty:
        empty = pd.DataFrame(columns=["group", "answer", "count", "n", "share"])
        return empty, []

    is_multi = _detect_multiselect(sub, column)
    size_order = sorted(sub["OrgSize"].dropna().unique().tolist())
    table = answer_shares_by_group(
        sub, column, "OrgSize", multi=is_multi, groups=size_order
    )
    return table, size_order


def n_by_zone_for_column(df: pd.DataFrame, column: str, zones: list[str] = ZONES) -> dict[str, int]:
    """Return respondent count n per zone for a specific column (missing excluded)."""
    if column not in df.columns:
        return {z: 0 for z in zones}
    return {
        z: int(df.loc[df["Zone"] == z, column].notna().sum())
        for z in zones
    }