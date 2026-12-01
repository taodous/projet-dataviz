"""Unit tests for Axis 4 (so_ai.axes.organisations)."""

import pandas as pd
import pytest

from so_ai import population as pop
from so_ai.axes import organisations as org


@pytest.fixture
def sample_survey() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Zone": [pop.FRANCE, pop.FRANCE, pop.EU_EXCL_FR, pop.EU_EXCL_FR, pop.REST_OF_WORLD],
            "AIUse": [
                "My organization provides approved AI tools and guidance for how to use them",
                "No, AI tools are not used at my organization",
                "My organization provides approved AI tools and guidance for how to use them",
                None,
                "No, AI tools are not used at my organization",
            ],
            "OrgSize": [
                "20 to 99 employees",
                "1,000 to 4,999 employees",
                "20 to 99 employees",
                "1,000 to 4,999 employees",
                "20 to 99 employees",
            ],
            "Industry": ["Software Development", "Banking", "Software Development", "Banking", "Retail"],
            "TechBudget": ["Yes", "No", "Yes", "Yes", "No"],
        }
    )


def test_filter_organisation_scope(sample_survey: pd.DataFrame) -> None:
    filtered = org.filter_organisation_scope(
        sample_survey,
        org_sizes=["20 to 99 employees"],
        industries=["Software Development"],
    )
    assert len(filtered) == 3
    assert set(filtered["OrgSize"]) == {"20 to 99 employees"}


def test_framing_by_zone_excludes_missing_from_n(sample_survey: pd.DataFrame) -> None:
    table, order = org.framing_by_zone(sample_survey, column="AIUse", zones=[pop.FRANCE, pop.EU_EXCL_FR])
    assert len(order) == 2
    fr_rows = table[table["group"] == pop.FRANCE]
    eu_rows = table[table["group"] == pop.EU_EXCL_FR]
    assert int(fr_rows["n"].iloc[0]) == 2
    # One missing AIUse in EU_EXCL_FR must be excluded from n
    assert int(eu_rows["n"].iloc[0]) == 1
    assert pytest.approx(eu_rows["share"].iloc[0]) == 1.0


def test_governance_by_org_size(sample_survey: pd.DataFrame) -> None:
    table, sizes = org.governance_by_org_size(sample_survey, column="AIUse", zone_filter=pop.FRANCE)
    assert sizes == ["1,000 to 4,999 employees", "20 to 99 employees"]
    assert set(table["n"]) == {1}