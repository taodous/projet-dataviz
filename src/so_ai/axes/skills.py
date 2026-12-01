"""Axis 5: Skills and reluctance.

Question for Numeum: How do respondents learn AI, and what holds them back?

Views computed here (the page app/pages/5_Skills_and_reluctance.py only draws them):
  1. learning_by_group()        Did respondents learn AI last year, and where (LearnAI)?
  2. channels_by_group()        Which channels they used to learn it (LearnAIHow, multi-select).
  3. reasons_among_avoiders()   Why they avoid AI, among those who avoid it (AIAvoid).
  4. share_by_band()            Learning at work / avoiding AI by years of experience (WorkExp).
  5. favorable_by_learning()    Attitude toward AI by how they learned it (AISentiment x LearnAI).

Pure pandas, no Streamlit import. Missing answers are excluded from every denominator.
"""

from __future__ import annotations

import pandas as pd

from so_ai.analysis import answer_shares_by_group, share_of

# ---------------------------------------------------------------- answer lists
# LearnAI (single choice), shown in this order: at work first, then on own, then no.
LEARN_AT_WORK = "Yes, at work"
LEARN_BOTH = "Yes, both on my own and at work"
LEARN_OWN = "Yes, on my own"
LEARN_NO = "No"
LEARN_ORDER = [LEARN_AT_WORK, LEARN_BOTH, LEARN_OWN, LEARN_NO]
LEARNED_AT_WORK = [LEARN_AT_WORK, LEARN_BOTH]  # counted as "learned AI at work"

# AIAvoid (single choice): the one answer that means "I do not avoid AI".
NOT_AVOID = "I do not avoid using AI at work or school"
# Every other AIAvoid answer is a reason for avoiding AI.
AVOID_REASONS = [
    "Concern over losing job skills or training an AI to replace you",
    "Moral or ethical concerns",
    "Issues with privacy or security",
    "Environmental concerns",
    "Difficulty or lack of training",
    "Other, please specify:",
]

# AISentiment answers counted as favorable.
FAVORABLE = ["Very favorable", "Somewhat favorable"]

# LearnAIHow (multi-select): shorter labels for the chart. Unknown answers keep their text.
CHANNEL_LABELS = {
    "AI CodeGen tools or AI-enabled apps": "AI tools themselves",
    "Other online resources (e.g. standard search, forum, online community)": "Other online resources",
    "Technical documentation (is generated for/by the tool or system)": "Technical documentation",
    "Videos (not associated with specific online course or certification)": "Videos",
    "Colleague or on-the-job training": "Colleague or on-the-job training",
    "Blogs or podcasts": "Blogs or podcasts",
    "Online Courses or Certification (includes all media types)": "Online courses or certification",
    "Stack Overflow or Stack Exchange": "Stack Overflow",
    "Books / Physical media": "Books",
    "School (i.e., University, College, etc)": "School or university",
    "Games or coding challenges": "Games or coding challenges",
    "Coding Bootcamp": "Coding bootcamp",
    "Other, please specify": "Other",
}

# ---------------------------------------------------------------- experience bands
# WorkExp = years of professional experience (number). Missing = no professional experience
# or no answer, so these respondents are left out of the experience views.
EXPERIENCE_BINS = [-0.5, 4.5, 9.5, 19.5, 200]
EXPERIENCE_BANDS = ["0-4 years", "5-9 years", "10-19 years", "20+ years"]


def experience_band(work_exp: pd.Series) -> pd.Series:
    """Turn WorkExp (years) into the 4 bands of EXPERIENCE_BANDS. Missing stays missing."""
    bands = pd.cut(work_exp, bins=EXPERIENCE_BINS, labels=EXPERIENCE_BANDS)
    return bands.astype("object").where(bands.notna(), None)


def add_experience_band(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of df with an Experience column (band of WorkExp)."""
    out = df.copy()
    out["Experience"] = experience_band(out["WorkExp"])
    return out


# ---------------------------------------------------------------- view 1: did they learn AI?
def learning_by_group(df: pd.DataFrame, group_col: str, groups: list[str]) -> pd.DataFrame:
    """LearnAI answers per group: group, answer, count, n, share. Shares sum to 1 per group."""
    return answer_shares_by_group(df, "LearnAI", group_col, order=LEARN_ORDER, groups=groups)


# ---------------------------------------------------------------- view 2: channels
def channels_by_group(df: pd.DataFrame, group_col: str, groups: list[str]) -> pd.DataFrame:
    """LearnAIHow (multi-select) per group, with short labels.

    share = respondents who picked the channel / respondents who answered LearnAIHow.
    A respondent can pick several channels, so shares do not sum to 1.
    """
    out = answer_shares_by_group(df, "LearnAIHow", group_col, multi=True, groups=groups)
    out["answer"] = out["answer"].map(lambda a: CHANNEL_LABELS.get(a, a))
    return out


def order_by_group(table: pd.DataFrame, group: str) -> list[str]:
    """Answers sorted by their share in `group` (largest first), for a sorted chart."""
    part = table[table["group"] == group].sort_values("share", ascending=False)
    rest = [a for a in table["answer"].unique() if a not in set(part["answer"])]
    return part["answer"].tolist() + rest


# ---------------------------------------------------------------- view 3: why they avoid
def avoiders(df: pd.DataFrame) -> pd.DataFrame:
    """Respondents who answered AIAvoid with a reason (i.e. who say they avoid AI)."""
    return df[df["AIAvoid"].notna() & (df["AIAvoid"] != NOT_AVOID)]


def reasons_among_avoiders(df: pd.DataFrame, group_col: str, groups: list[str]) -> pd.DataFrame:
    """Reasons given by the respondents who avoid AI, per group. Shares sum to 1 per group."""
    return answer_shares_by_group(avoiders(df), "AIAvoid", group_col, groups=groups)


# ---------------------------------------------------------------- view 4: by experience
def share_by_band(
    df: pd.DataFrame,
    column: str,
    positive: list[str],
    group_col: str,
    groups: list[str],
    band_col: str = "Experience",
    bands: list[str] = EXPERIENCE_BANDS,
) -> pd.DataFrame:
    """Share of `positive` answers to `column`, per group and per experience band.

    Returns columns: group, band, share (0-1, NaN when n = 0), n.
    """
    rows = []
    for g in groups:
        for b in bands:
            part = df[(df[group_col] == g) & (df[band_col] == b)]
            share, n = share_of(part, column, positive)
            rows.append({"group": g, "band": b, "share": share, "n": n})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- view 5: learning vs attitude
def favorable_by_learning(df: pd.DataFrame, group_col: str, groups: list[str]) -> pd.DataFrame:
    """Share favorable to AI (AISentiment), per LearnAI answer and per group.

    Only respondents who answered both questions are counted.
    Returns columns: group, answer (LearnAI), share (0-1), n.
    """
    both = df[df["LearnAI"].notna() & df["AISentiment"].notna()]
    rows = []
    for g in groups:
        for learn in LEARN_ORDER:
            part = both[(both[group_col] == g) & (both["LearnAI"] == learn)]
            share, n = share_of(part, "AISentiment", FAVORABLE)
            rows.append({"group": g, "answer": learn, "share": share, "n": n})
    return pd.DataFrame(rows)
