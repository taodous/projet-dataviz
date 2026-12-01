"""Tests of axis 1 (adoption and usage) on a small hand-made table (no download needed)."""

import math

import pandas as pd
import pytest

from so_ai import population as pop
from so_ai.axes import adoption as ad
from so_ai.data import clean

NO_AI = "I don’t use AI tools"
CODE = "AI coding assistants or coding agents"
CHAT = "General-purpose AI chat tools"


@pytest.fixture
def survey():
    return clean(pd.DataFrame({
        "Country": ["France", "France", "France", "Germany", "Germany", None],
        "WorkExp": [1, 4, 25, 12, None, 3],
        "OrgSize": ["Less than 20 employees", "I don’t know", "10,000 or more employees",
                    "Just me - I am a freelancer, sole proprietor, etc.", "500 to 999 employees", None],
        "ICorPM": ["Individual contributor", "People manager", None,
                   "Individual contributor", "Individual contributor", None],
        "AISelect": [f"{CODE};{CHAT}", NO_AI, CHAT, CODE, None, CODE],
        "AIFreq_1": ["Daily", None, None, "Weekly", None, "Daily"],
        "AIFreq_2": ["Weekly", None, "Monthly or Infrequent", None, None, None],
        "AIFreq_3": [None] * 6,
        "AIFreq_4": [None] * 6,
        "AIDaily": ["4+ hours/day", None, None, None, None, "1-2 hours/day"],
        "AIToolCount": [3, None, 1, 1e15, None, 2],
        "AICodeAgentHaveWorkedWith": ["Claude Code;GitHub Copilot", None, None, "GitHub Copilot", None, "Cursor"],
        "LLMHaveWorkedWith": ["Mistral AI;OpenAI", None, "Mistral AI", "OpenAI", None, None],
    }))


def test_experience_band_edges():
    bands = ad.experience_band(pd.Series([0, 2, 3, 10, 11, 21, None]))
    assert bands.tolist()[:6] == ["0-2 years", "0-2 years", "3-5 years", "6-10 years",
                                  "11-20 years", "More than 20 years"]
    assert pd.isna(bands.iloc[6])


def test_add_group_org_size_drops_dont_know(survey):
    out, groups = ad.add_group(survey, "org_size")
    assert groups == ad.ORG_SIZE_ORDER
    g = out["Group"]
    assert [g.iloc[i] for i in (0, 2, 3)] == ["Fewer than 100", "1,000 or more",
                                              "Freelancer / sole proprietor"]
    assert pd.isna(g.iloc[1])


def test_add_group_zone_leaves_no_country_out(survey):
    out, groups = ad.add_group(survey, "zone")
    assert groups == pop.ZONES
    assert pd.isna(out["Group"].iloc[5])


def test_daily_user_missing_for_non_users(survey):
    out = ad.add_daily_user(survey)
    d = out["DailyUser"]
    assert [d.iloc[i] for i in (0, 2, 3)] == ["Yes", "No", "No"]
    assert pd.isna(out["DailyUser"].iloc[1])


def test_tool_count_drops_implausible_values(survey):
    cleaned = ad.clean_tool_count(survey["AIToolCount"])
    assert cleaned.notna().sum() == 3          # 1e15 and missing answers excluded
    out = ad.add_tool_count_band(survey)
    assert out["ToolCountBand"].tolist()[0] == "3"
    assert out["ToolCountBand"].tolist()[2] == "1"
    assert pd.isna(out["ToolCountBand"].iloc[3])


def test_summary_by_group(survey):
    df, groups = ad.prepare(survey, "zone")
    table = ad.summary_by_group(df, groups).set_index("group")
    fr = table.loc[pop.FRANCE]
    assert fr.n_uses_ai == 3 and math.isclose(fr.uses_ai, 2 / 3)
    assert fr.n_daily == 2 and math.isclose(fr.daily, 1 / 2)
    assert fr.n_tools == 2 and fr.median_tools == 2.0
    # Germany: one valid tool count only (1e15 dropped -> none), one AISelect answer
    eu = table.loc[pop.EU_EXCL_FR]
    assert eu.n_uses_ai == 1 and eu.n_tools == 0 and math.isnan(eu.median_tools)
    assert math.isclose(ad.gap_pp(table.reset_index(), "uses_ai", pop.FRANCE, pop.EU_EXCL_FR), -100 / 3)


def test_tool_kinds_denominator(survey):
    df, groups = ad.prepare(survey, "zone")
    all_resp = ad.tool_kinds_by_group(df, [pop.FRANCE]).set_index("answer")
    users = ad.tool_kinds_by_group(df, [pop.FRANCE], users_only=True).set_index("answer")
    assert NO_AI not in all_resp.index
    assert all_resp.loc[CHAT, "n"] == 3 and users.loc[CHAT, "n"] == 2
    assert math.isclose(users.loc[CHAT, "share"], 1.0)


def test_frequency_sums_to_one(survey):
    df, _ = ad.prepare(survey, "zone")
    out = ad.frequency_by_group(df, CHAT, [pop.FRANCE])
    assert out["answer"].tolist() == ad.FREQ_ORDER
    assert math.isclose(out["share"].sum(), 1.0)
    assert out["n"].iloc[0] == 2


def test_products_same_rows_in_every_group(survey):
    df, groups = ad.prepare(survey, "zone")
    out = ad.products_by_group(df, "AICodeAgentHaveWorkedWith", [pop.FRANCE, pop.EU_EXCL_FR], top=2)
    assert out["answer"].tolist()[:2] == ["GitHub Copilot", "Claude Code"]
    assert len(out) == 4
    fr = out[out.group == pop.FRANCE].set_index("answer")
    assert fr.loc["Claude Code", "n"] == 1


def test_restrict_scope(survey):
    assert len(ad.restrict_scope(survey, "France")) == 3
    assert len(ad.restrict_scope(survey, "France + rest of the EU")) == 5
