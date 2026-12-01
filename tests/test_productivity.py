"""Tests of axis 3 (productivity by task) on a small hand-made table (no download needed)."""

import math

import pandas as pd
import pytest

from so_ai import population as pop
from so_ai.axes import productivity as pr
from so_ai.data import clean

FR, EU = pop.FRANCE, pop.EU_EXCL_FR
DESIGN, COMM = "Design", "Communication"
CODE = "Generating code in a familiar area"
DEBUG = "Debugging, troubleshooting, or refactoring code"
SECU = "Finding or fixing security issues"


@pytest.fixture
def survey():
    """6 respondents: 3 in France, 2 in Germany, 1 without country.

    Only AIImpact_1 (Design), AIImpact_7 (Communication), AISat_1 and AISat_7 are filled;
    the other task columns are empty (missing answers).
    """
    df = pd.DataFrame({
        "Country": ["France", "France", "France", "Germany", "Germany", None],
        "WorkExp": [1, 5, 20, 9, None, 30],
        "OrgSize": ["Less than 20 employees", "I don’t know", "10,000 or more employees",
                    "100 to 499 employees", "1,000 to 4,999 employees", None],
        "AISelect": ["x"] * 6,
        # Design: France = Very useful, Useful, Not applicable  -> 2 rated, 2 positive
        #         Germany = No strong opinion, missing           -> 1 rated, 0 positive
        "AIImpact_1": ["Very useful", "Useful", "Not applicable", "No strong opinion", None, "Useful"],
        # Communication: France = 1 positive out of 3, Germany = 1 out of 2
        "AIImpact_7": ["Useful", "More impractical than useful, not useful", "No strong opinion",
                       "Very useful", "More impractical than useful, not useful", None],
        "AISat_1": ["Greatly improved", "No change", "Somewhat decreased", "Somewhat improved", None, None],
        "AISat_7": ["No change", "No change", "Somewhat improved", None, None, None],
        "AIWorkCurrentlyUse": [f"{CODE};{DEBUG}", CODE, None, DEBUG, None, None],
        "AIWorkExpectMore": [SECU, None, f"{SECU};{CODE}", None, None, None],
        "AIWorkExpectLess": [None, DEBUG, None, None, None, None],
    })
    for task in range(2, 7):
        df[f"AIImpact_{task}"] = None
        df[f"AISat_{task}"] = None
    return pr.add_groups(clean(df))


def test_add_groups_bands(survey):
    assert survey["ExperienceBand"].tolist()[:4] == ["Less than 5 years", "5-9 years", "20 years or more", "5-9 years"]
    assert survey["ExperienceBand"].iloc[4] is None                    # missing WorkExp stays missing
    org = survey["OrgSizeBand"]
    assert pd.isna(org.iloc[1])                                        # "I don't know" -> missing
    assert org.iloc[[0, 2, 3, 4]].tolist() == ["Freelancer or fewer than 20", "5,000 or more",
                                               "20 to 499", "500 to 4,999"]


def test_answers_by_task_excludes_missing_and_not_applicable(survey):
    fr = survey[survey["Zone"] == FR]
    table = pr.answers_by_task(fr, "usefulness")
    design = table[table["task"] == DESIGN].set_index("answer")
    assert (design["n"] == 2).all()                                    # "Not applicable" left out
    assert design.loc["Very useful", "share"] == 0.5
    assert design["share"].sum() == pytest.approx(1)
    assert "Not applicable" not in table["answer"].values
    # A task nobody answered has n = 0 and no share.
    review = table[table["task"] == "Review"]
    assert (review["n"] == 0).all() and review["share"].isna().all()


def test_rated_any(survey):
    # Row 3 (France) rated Design "Not applicable" but rated Communication: kept.
    assert len(pr.rated_any(survey, "usefulness")) == 6
    assert len(pr.rated_any(survey, "satisfaction")) == 4
    assert len(pr.answered_workflow(survey)) == 4


def test_positive_share_overall_and_by_group(survey):
    overall = pr.positive_share_by_task(survey, "usefulness").set_index("task")
    assert overall.loc[DESIGN, "n"] == 4 and overall.loc[DESIGN, "positive"] == 3
    by_zone = pr.positive_share_by_task(survey, "usefulness", "Zone", [FR, EU])
    design = by_zone[by_zone["task"] == DESIGN].set_index("group")
    assert design.loc[FR, "share"] == 1.0 and design.loc[FR, "n"] == 2
    assert design.loc[EU, "share"] == 0.0 and design.loc[EU, "n"] == 1
    # Satisfaction: positive = Somewhat or Greatly improved.
    sat = pr.positive_share_by_task(survey[survey["Zone"] == FR], "satisfaction").set_index("task")
    assert sat.loc[DESIGN, "share"] == pytest.approx(1 / 3)


def test_task_order(survey):
    table = pr.positive_share_by_task(survey, "usefulness", "Zone", [FR, EU])
    order = pr.task_order(table, group=FR)
    assert order[:2] == [DESIGN, COMM]                                 # 100% then 33%
    assert len(order) == 7                                             # empty tasks (NaN) sorted last


def test_gap_by_task(survey):
    table = pr.positive_share_by_task(survey, "usefulness", "Zone", [FR, EU])
    gaps = pr.gap_by_task(table, FR, EU).set_index("task")
    assert gaps.loc[DESIGN, "gap_pp"] == pytest.approx(100)
    assert gaps.loc[COMM, "gap_pp"] == pytest.approx((1 / 3 - 1 / 2) * 100)
    assert gaps.loc[COMM, "n_a"] == 3 and gaps.loc[COMM, "n_b"] == 2
    assert list(gaps.index) == list(pr.TASKS.values())


def test_usefulness_vs_satisfaction(survey):
    table = pr.usefulness_vs_satisfaction(survey[survey["Zone"] == FR]).set_index("task")
    assert table.loc[DESIGN, "usefulness"] == 1.0
    assert table.loc[DESIGN, "satisfaction"] == pytest.approx(1 / 3)
    assert table.loc[DESIGN, "gap_pp"] == pytest.approx(-200 / 3)
    assert table.loc[DESIGN, "n_usefulness"] == 2 and table.loc[DESIGN, "n_satisfaction"] == 3


def test_workflow_now_vs_next(survey):
    flow = pr.workflow_now_vs_next(survey).set_index("step")
    # 4 respondents answered at least one of the 3 AIWork* columns.
    assert (flow["n"] == 4).all()
    assert flow.loc[CODE, "now"] == 2 and flow.loc[CODE, "now_share"] == 0.5
    assert flow.loc[SECU, "more"] == 2 and flow.loc[SECU, "now"] == 0
    assert flow.loc[DEBUG, "less"] == 1
    assert flow.index[0] in (CODE, DEBUG)                              # sorted by now_share


def test_workflow_counts_a_respondent_once_per_step():
    df = pd.DataFrame({"AIWorkCurrentlyUse": [f"{CODE};{CODE}"], "AIWorkExpectMore": [None],
                       "AIWorkExpectLess": [None]})
    flow = pr.workflow_now_vs_next(df).set_index("step")
    assert flow.loc[CODE, "now"] == 1 and flow.loc[CODE, "now_share"] == 1.0


def test_key_figures(survey):
    k = pr.key_figures(survey)
    assert k["best"]["task"] == DESIGN and k["worst"]["task"] == COMM
    assert k["top_tasks"] == [DESIGN, COMM]                            # only 2 tasks rated in France
    assert k["largest_gap"]["task"] == DESIGN
    assert k["n_tasks_compared"] == 2 and k["sat_below_use"] == 1      # Design below, Communication equal
    assert k["top_expect_more"]["step"] == SECU
    assert math.isclose(k["top_expect_more"]["share"], 2 / 3)
