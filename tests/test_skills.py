"""Tests of axis 5 (skills and reluctance) on a small hand-made table."""

import math

import pandas as pd
import pytest

from so_ai import population as pop
from so_ai.axes import skills


@pytest.fixture
def survey():
    df = pd.DataFrame({
        "Zone": [pop.FRANCE, pop.FRANCE, pop.FRANCE, pop.EU_EXCL_FR, pop.EU_EXCL_FR],
        "WorkExp": [2.0, 7.0, None, 25.0, 4.0],
        "LearnAI": ["Yes, at work", "No", "Yes, on my own", "Yes, both on my own and at work", None],
        "LearnAIHow": ["Colleague or on-the-job training;Coding Bootcamp", None,
                       "Coding Bootcamp", "Colleague or on-the-job training", None],
        "AIAvoid": [skills.NOT_AVOID, "Moral or ethical concerns", "Environmental concerns",
                    "Moral or ethical concerns", None],
        "AISentiment": ["Very favorable", "Very unfavorable", "Neutral", "Somewhat favorable", None],
    })
    return skills.add_experience_band(df)


def test_experience_bands(survey):
    assert survey["Experience"].tolist() == ["0-4 years", "5-9 years", None, "20+ years", "0-4 years"]


def test_learning_by_group_sums_to_one(survey):
    out = skills.learning_by_group(survey, "Zone", [pop.FRANCE])
    assert out["answer"].tolist() == skills.LEARN_ORDER
    assert out["n"].iloc[0] == 3
    assert math.isclose(out["share"].sum(), 1.0)


def test_channels_use_short_labels_and_multi_select(survey):
    out = skills.channels_by_group(survey, "Zone", [pop.FRANCE]).set_index("answer")
    assert out.loc["Coding bootcamp", "count"] == 2
    assert out.loc["Colleague or on-the-job training", "share"] == 0.5
    assert out["share"].sum() > 1  # several answers per respondent


def test_reasons_exclude_non_avoiders(survey):
    out = skills.reasons_among_avoiders(survey, "Zone", [pop.FRANCE])
    assert skills.NOT_AVOID not in out["answer"].tolist()
    assert out["n"].iloc[0] == 2


def test_share_by_band(survey):
    out = skills.share_by_band(survey, "LearnAI", skills.LEARNED_AT_WORK, "Zone", [pop.FRANCE])
    row = out.set_index("band")
    assert row.loc["0-4 years", "share"] == 1.0 and row.loc["0-4 years", "n"] == 1
    assert row.loc["5-9 years", "share"] == 0.0
    assert math.isnan(row.loc["20+ years", "share"]) and row.loc["20+ years", "n"] == 0


def test_favorable_by_learning(survey):
    out = skills.favorable_by_learning(survey, "Zone", [pop.FRANCE]).set_index("answer")
    assert out.loc["Yes, at work", "share"] == 1.0
    assert out.loc["No", "share"] == 0.0
    assert out["n"].sum() == 3


def test_order_by_group():
    table = pd.DataFrame({"group": ["A", "A", "B"], "answer": ["x", "y", "z"], "share": [0.1, 0.5, 0.9]})
    assert skills.order_by_group(table, "A") == ["y", "x", "z"]
