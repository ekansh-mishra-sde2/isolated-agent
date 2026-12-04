"""POL-SVC-006 is the single source of truth for service-request queues and their SLAs.

Working days convert at 24 hours per day (docs/DECISIONS.md D8). The policy wording is kept
alongside the hours so customer messages quote the policy, not the conversion.
"""

import pytest

from grounded_agent.tools.queues import PolicyFormatError, load_queues, parse_queues

EXPECTED = {
    "CARDS_URGENT": (4, "4 hours"),
    "DISPUTES": (48, "2 working days"),
    "SELFSERVE": (24, "1 working day"),
    "CREDIT_OPS": (72, "3 working days"),
    "PAYMENTS": (48, "2 working days"),
    "COMPLAINTS": (120, "5 working days"),
    "GENERAL": (24, "1 working day"),
}


def summary(queues) -> dict:
    return {name: (q.sla_hours, q.sla_text) for name, q in queues.items()}


# --- the supplied policy ----------------------------------------------------------------


def test_parses_every_queue_in_the_supplied_policy(svc006_text):
    assert summary(parse_queues(svc006_text)) == EXPECTED


def test_load_queues_reads_the_policy_from_the_corpus_by_default():
    assert summary(load_queues()) == EXPECTED


def test_keeps_the_intent_each_queue_serves(svc006_text):
    queues = parse_queues(svc006_text)
    assert queues["DISPUTES"].intent == "Transaction dispute"
    assert queues["CARDS_URGENT"].intent == "Card block or replacement"


def test_general_is_marked_as_the_human_review_fallback(svc006_text):
    queues = parse_queues(svc006_text)
    assert queues["GENERAL"].is_fallback
    assert [name for name, q in queues.items() if q.is_fallback] == ["GENERAL"]


# --- policy changes flow through --------------------------------------------------------


def test_a_changed_sla_flows_through_without_code_changes(svc006_text):
    changed = svc006_text.replace("DISPUTES, SLA 2 working days", "DISPUTES, SLA 3 working days")
    assert parse_queues(changed)["DISPUTES"].sla_hours == 72


def test_a_new_queue_in_the_policy_is_picked_up(svc006_text):
    changed = svc006_text.replace(
        "- Complaint ->",
        "- Fee query -> FEES_REVIEW, SLA 6 hours\n- Complaint ->",
    )
    queues = parse_queues(changed)
    assert queues["FEES_REVIEW"].sla_hours == 6
    assert queues["COMPLAINTS"].sla_hours == 120


# --- format drift fails loudly instead of guessing --------------------------------------


def test_unparseable_routing_line_fails_loudly(svc006_text):
    broken = svc006_text.replace("DISPUTES, SLA 2 working days", "DISPUTES, SLA two working days")
    with pytest.raises(PolicyFormatError, match="DISPUTES"):
        parse_queues(broken)


def test_duplicate_queue_fails_loudly(svc006_text):
    duplicated = svc006_text.replace(
        "- Complaint ->", "- Another dispute -> DISPUTES, SLA 9 hours\n- Complaint ->"
    )
    with pytest.raises(PolicyFormatError, match="DISPUTES"):
        parse_queues(duplicated)


def test_missing_fallback_queue_fails_loudly(svc006_text):
    without_fallback = svc006_text.split("Any request that cannot")[0]
    with pytest.raises(PolicyFormatError, match="fallback"):
        parse_queues(without_fallback)


def test_document_with_no_routing_lines_fails_loudly():
    with pytest.raises(PolicyFormatError):
        parse_queues("# Service Request Routing\n\nNothing here.\n")
