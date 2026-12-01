"""Analysis for the trust and verification axis."""

from __future__ import annotations

import pandas as pd

from so_ai.analysis import answer_shares, answer_shares_by_group
from so_ai.population import ZONES

TRUST_ORDER = [
    "I trust it for many tasks, including important work decisions",
    "I trust it for many tasks, but not important work decisions",
    "I trust it when I can easily verify the output",
    "I trust it for low-risk work tasks only",
    "I do not trust it for most work tasks",
    "Not sure / I do not use AI tools",
]

COMPLEXITY_ORDER = [
    "Very well at handling complex tasks",
    "Good, but not great at handling complex tasks",
    "Neither good or bad at handling complex tasks",
    "Bad at handling complex tasks",
    "Very poor at handling complex tasks",
    "I don't use AI tools for complex tasks / I don't know",
]

SOURCE_IMPORTANCE_ORDER = [
    "Very important",
    "Important",
    "Somewhat important",
    "Not very important",
    "Least important",
]

INFORMATION_CONTROL_ORDER = [
    "I decide exactly what information to give the AI tool",
    "I choose from available sources, files, or systems",
    "Someone else manages what information the AI tool can access",
    "The AI tool chooses the information automatically",
    "I am not sure what information the AI tool uses",
    "I do not use AI tools or agents for work",
]


def trust_by_zone(df: pd.DataFrame, zones: list[str] | None = None) -> pd.DataFrame:
    """Distribution of trust in AI output by zone."""
    return answer_shares_by_group(
        df, "AITrust", "Zone", order=TRUST_ORDER,
        groups=ZONES if zones is None else zones,
    )


def complexity_by_zone(df: pd.DataFrame, zones: list[str] | None = None) -> pd.DataFrame:
    """Perceived AI performance on complex development tasks by zone."""
    return answer_shares_by_group(
        df, "AIComplex", "Zone", order=COMPLEXITY_ORDER,
        groups=ZONES if zones is None else zones,
    )


def verification_by_zone(df: pd.DataFrame, zones: list[str] | None = None) -> pd.DataFrame:
    """Verification actions before using AI-generated answers, by zone.

    Shares are per action among respondents who answered AIWorkNext; they do not
    sum to 100% because respondents may select multiple actions.
    """
    order = answer_shares(df, "AIWorkNext", multi=True)["answer"].tolist()
    return answer_shares_by_group(
        df, "AIWorkNext", "Zone", multi=True, order=order,
        groups=ZONES if zones is None else zones,
    )


def mistakes_by_zone(df: pd.DataFrame, zones: list[str] | None = None) -> pd.DataFrame:
    """AI mistakes reported as costing time, by zone (multi-select)."""
    order = answer_shares(df, "Disruption", multi=True)["answer"].tolist()
    return answer_shares_by_group(
        df, "Disruption", "Zone", multi=True, order=order,
        groups=ZONES if zones is None else zones,
    )


def source_attribution_by_zone(
    df: pd.DataFrame, zones: list[str] | None = None
) -> pd.DataFrame:
    """Importance respondents place on source attribution, by zone."""
    return answer_shares_by_group(
        df, "KnowledgeSourceAI", "Zone",
        order=SOURCE_IMPORTANCE_ORDER,
        groups=ZONES if zones is None else zones,
    )


def information_control_by_zone(
    df: pd.DataFrame, zones: list[str] | None = None
) -> pd.DataFrame:
    """Respondents' control over the information AI tools can use, by zone."""
    return answer_shares_by_group(
        df, "KnowAgentTrust", "Zone",
        order=INFORMATION_CONTROL_ORDER,
        groups=ZONES if zones is None else zones,
    )
