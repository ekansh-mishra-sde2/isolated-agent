"""Drift tests: every rule threshold must still be stated, with the same value, in its source.

If a policy document is edited (the panel will change one live), the matching test fails and
names the constant to update, instead of the agent silently applying a stale rule.
"""

import pytest

from grounded_agent.policy.reason_codes import REASON_CODE_SOURCE, REASON_CODES
from grounded_agent.policy.rules import format_inr
from grounded_agent.policy.thresholds import ALL_THRESHOLDS


def collapse(text: str) -> str:
    return " ".join(text.split())


def value_forms(value: float) -> set[str]:
    """Ways a value can be written in the corpus: 1,50,000 / 40% / 1.25 / 2.0 / 6."""
    if isinstance(value, float) and value < 1:
        return {f"{round(value * 100):g}%"}
    forms = {f"{value:g}", f"{float(value):.1f}"}
    if float(value).is_integer():
        forms.add(format_inr(int(value)).removeprefix("₹"))
    return forms


@pytest.mark.parametrize("name, threshold", ALL_THRESHOLDS.items())
def test_threshold_is_still_stated_in_its_source(corpus, name, threshold):
    source = collapse(corpus.chunk(threshold.source).text)
    assert threshold.evidence in source, f"{name}: policy text changed in {threshold.source}"


@pytest.mark.parametrize("name, threshold", ALL_THRESHOLDS.items())
def test_threshold_value_matches_its_evidence(name, threshold):
    assert any(form in threshold.evidence for form in value_forms(threshold.value)), name


@pytest.mark.parametrize("name, threshold", ALL_THRESHOLDS.items())
def test_threshold_source_is_governed_policy(corpus, name, threshold):
    assert corpus.chunk(threshold.source).governed, name


def test_thresholds_cover_the_rules_the_engine_applies():
    expected = {
        "MIN_BEHAVIOURAL_SCORE",
        "MIN_AVG_UTILISATION",
        "INCREASE_COOLING_OFF_MONTHS",
        "ADVERSE_ACTION_DAYS",
        "MAX_LIMIT_MULTIPLE",
        "THIN_FILE_HISTORY_MONTHS",
        "THIN_FILE_CAP_MULTIPLE",
        "KYC_GRACE_DAYS",
        "KYC_REFRESH_YEARS_HIGH",
        "KYC_REFRESH_YEARS_MEDIUM",
        "KYC_REFRESH_YEARS_LOW",
        "FEE_WAIVER_SPEND_CLASSIC",
        "FEE_WAIVER_SPEND_SIGNATURE",
        "REVOLVE_RATE_PCT_CLASSIC",
        "REVOLVE_RATE_PCT_SIGNATURE",
        "PROVISIONAL_CREDIT_DAYS_CARD_PRESENT",
        "PROVISIONAL_CREDIT_DAYS_OTHER",
    }
    assert expected <= set(ALL_THRESHOLDS)


@pytest.mark.parametrize("code, text", REASON_CODES.items())
def test_reason_codes_match_pol_gov_009(corpus, code, text):
    assert f"{code} {text}" in collapse(corpus.chunk(REASON_CODE_SOURCE).text)


def test_there_are_exactly_six_approved_reason_codes():
    assert list(REASON_CODES) == [f"AA0{i}" for i in range(1, 7)]
