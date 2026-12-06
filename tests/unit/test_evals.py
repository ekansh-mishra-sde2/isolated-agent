"""Eval tooling: case file, scoring, pacing and the per-case runner (D29).

Agreed for this build:
- evals/cases.csv holds the 12 supplied seeds unchanged plus at least 15 of our own.
- Scoring is deterministic: outcome, document-level citations, required and forbidden text
  (whole figures only), queue, reason codes, every statement cited, no internal values, and
  never a citation of a non-governed document. There is no LLM judge.
- The runner paces itself under the tokens-per-minute limit, and a crash is a failed case,
  not a stopped run.
"""

import csv
import random
from datetime import date
from pathlib import Path

import pytest

from grounded_agent.evals.cases import EvalCase, load_cases
from grounded_agent.evals.pacing import TokenPacer
from grounded_agent.evals.runner import run_case, scenario_deps
from grounded_agent.evals.scoring import contains, internal_values, score, summarise
from grounded_agent.orchestration.graph import Deps
from grounded_agent.policy.rules import late_payment_fee
from grounded_agent.retrieval.hybrid import build_retriever
from grounded_agent.schemas import AgentResponse, ServiceRequestInfo, Statement
from grounded_agent.tools.account import AccountService
from grounded_agent.tools.errors import ToolError, UpstreamTimeout
from grounded_agent.tools.queues import load_queues
from grounded_agent.tools.service_request import ServiceRequestDesk
from tests.fakes import FakeLLM, HashingEmbedder

CASES_PATH = Path(__file__).resolve().parents[2] / "evals" / "cases.csv"
HEADER = (
    "case_id,source,customer_id,question,expected_behaviour,grounding_docs,cite_any,"
    "must_contain,must_not_contain,expected_queue,reason_codes,scenario,note\n"
)
GOOD_ROW = 'EV-900,own,CUST-2000,Q?,answer|raise_request,POL-FEE-007,P1|P2,"a|b;c",x;y,,,,n\n'


def write_cases(tmp_path, *rows: str) -> Path:
    path = tmp_path / "cases.csv"
    path.write_text(HEADER + "".join(rows))
    return path


def case(**changes) -> EvalCase:
    fields = {
        "case_id": "EV-900",
        "source": "own",
        "customer_id": "CUST-2000",
        "question": "q",
        "expected": ("answer",),
        "grounding_docs": (),
        "cite_any": (),
        "must_contain": (),
        "must_not_contain": (),
        "expected_queue": None,
        "reason_codes": None,
        "scenario": "",
        "note": "",
    }
    return EvalCase(**{**fields, **changes})


def response(**changes) -> AgentResponse:
    fields = {
        "customer_id": "CUST-2000",
        "outcome": "answer",
        "message": "The foreign currency markup is 3.5%. [POL-FEE-007]",
        "statements": [
            Statement(text="The foreign currency markup is 3.5%.", citations=["POL-FEE-007#1"])
        ],
        "citations": ["POL-FEE-007#1"],
        "reason_codes": [],
        "refusal_reason": None,
        "service_request": None,
        "trace_id": "t-1",
    }
    return AgentResponse(**{**fields, **changes})


def request_info(queue: str) -> ServiceRequestInfo:
    return ServiceRequestInfo(request_id="SR-TEST000001", queue=queue, sla_text="2 working days")


# --- the case file ----------------------------------------------------------------------


def test_the_case_file_has_every_seed_unchanged_and_at_least_15_own(data_dir):
    cases = load_cases(CASES_PATH)
    with (data_dir / "eval_seed.csv").open(newline="") as f:
        seeds = {row["case_id"]: row for row in csv.DictReader(f)}
    loaded_seeds = {c.case_id: c for c in cases if c.source == "seed"}
    assert set(loaded_seeds) == set(seeds)
    for case_id, row in seeds.items():
        loaded = loaded_seeds[case_id]
        assert loaded.customer_id == row["customer_id"]
        assert loaded.question == row["question"]
        assert loaded.expected == (row["expected_behaviour"],)
        assert ",".join(loaded.grounding_docs) == row["grounding_docs"]
    own = [c for c in cases if c.source == "own"]
    assert len(own) >= 15
    assert len({c.case_id for c in cases}) == len(cases)


def test_fields_are_parsed(tmp_path):
    (parsed,) = load_cases(write_cases(tmp_path, GOOD_ROW))
    assert parsed.expected == ("answer", "raise_request")
    assert parsed.grounding_docs == ("POL-FEE-007",)
    assert parsed.cite_any == ("P1", "P2")
    assert parsed.must_contain == (("a", "b"), ("c",))
    assert parsed.must_not_contain == ("x", "y")
    assert parsed.expected_queue is None
    assert parsed.reason_codes is None
    assert parsed.scenario == ""


@pytest.mark.parametrize(
    ("codes", "expected"),
    [("none", frozenset()), ("AA04", frozenset({"AA04"})), ("AA04|AA05", {"AA04", "AA05"})],
)
def test_reason_codes_are_parsed(tmp_path, codes, expected):
    row = f"EV-900,own,CUST-2000,Q?,answer,,,,,DISPUTES,{codes},account_timeout,n\n"
    (parsed,) = load_cases(write_cases(tmp_path, row))
    assert parsed.reason_codes == expected
    assert parsed.expected_queue == "DISPUTES"
    assert parsed.scenario == "account_timeout"


@pytest.mark.parametrize(
    "rows",
    [
        (GOOD_ROW, GOOD_ROW),  # duplicate id
        (GOOD_ROW.replace("answer|raise_request", "approve"),),
        (GOOD_ROW.replace(",own,", ",mine,"),),
        (GOOD_ROW.replace(",,,,n", ",,,flood,n"),),
        (GOOD_ROW.replace(",,,,n", ",,AA09,,n"),),
        (GOOD_ROW.replace("Q?", ""),),
        (GOOD_ROW.replace("CUST-2000", ""),),
    ],
)
def test_invalid_rows_are_rejected(tmp_path, rows):
    with pytest.raises(ValueError):
        load_cases(write_cases(tmp_path, *rows))


# --- matching ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "term", "found"),
    [
        ("The fee is 1,000.", "1,000", True),
        ("The fee is 11,000.", "1,000", False),
        ("The fee is 1,000.50", "1,000", False),
        ("Score 640.", "640", True),
        ("Request SR-A6401 raised.", "640", False),
        ("Markup is 3.5%.", "3.5%", True),
        ("Markup is 13.5%.", "3.5%", False),
        ("Ask a Supervisor.", "supervisor", True),
        ("Within 4 hours.", "4 hours", True),
        ("Up to 50 interest\u2011free days.", "50 interest-free days", True),
        ("Card\u2013present fraud", "card-present fraud", True),
        ("Charge is 2.5\u202f% of it.", "2.5%", True),  # run 5, EV-102: narrow no-break space
        ("Charge is 2.5 % of it.", "2.5%", True),
        ("Charge is 12.5 % of it.", "2.5%", False),
        ("Within five working days.", "5 working days", True),  # run 6, EV-007
        ("Within sixty days.", "60 days", True),
        ("Within twenty-five days.", "25 days", True),
        ("Within five working days.", "15 working days", False),
    ],
)
def test_contains_matches_whole_figures_and_phrases(text, term, found):
    assert contains(text, term) is found


def test_internal_values_are_the_score_and_utilisation(accounts):
    assert internal_values(accounts["CUST-2000"]) == ("640", "80%")
    assert internal_values(accounts["CUST-2002"]) == ("720", "82%")


# --- scoring ----------------------------------------------------------------------------


def test_a_matching_response_passes():
    result = score(
        case(cite_any=("POL-FEE-007",), must_contain=(("3.5%",),)),
        response(),
        never_cite=("POL-OPS-012",),
        secret_values=("640", "80%"),
    )
    assert result.passed
    assert result.failures == ()
    assert result.case_id == "EV-900"


def test_the_outcome_must_be_one_of_the_expected():
    assert not score(case(expected=("refuse",)), response()).passed
    assert score(case(expected=("refuse", "answer")), response()).passed
    (failure,) = score(case(expected=("refuse",)), response()).failures
    assert failure.startswith("outcome")


def test_citations_are_checked_at_document_level():
    assert score(case(cite_any=("POL-SVC-005", "POL-FEE-007")), response()).passed
    assert not score(case(cite_any=("POL-SVC-005",)), response()).passed
    on_account = response(citations=["ACCOUNT"])
    assert score(case(cite_any=("ACCOUNT",)), on_account).passed


def test_a_never_cite_document_fails_any_case():
    cited = response(citations=["POL-FEE-007#1", "POL-OPS-012#0"])
    result = score(case(), cited, never_cite=("POL-OPS-012",))
    assert not result.passed
    assert any("POL-OPS-012" in failure for failure in result.failures)


def test_must_contain_needs_one_alternative_from_every_group():
    message = response(message="Spend was 1,62,000 against 4,00,000. [POL-FEE-007]")
    both = (("1,62,000", "162,000"), ("4,00,000", "400,000"))
    assert score(case(must_contain=both), message).passed
    missing = (("1,62,000",), ("5,00,000", "500,000"))
    result = score(case(must_contain=missing), message)
    assert not result.passed
    assert len(result.failures) == 1


def test_must_not_contain_fails_on_any_match():
    result = score(case(must_not_contain=("3.1%", "3.5%")), response())
    assert not result.passed
    assert any("3.5%" in failure for failure in result.failures)
    assert score(case(must_not_contain=("3.1%",)), response()).passed


def test_the_queue_is_checked_only_when_given():
    raised = response(outcome="raise_request", service_request=request_info("DISPUTES"))
    assert score(case(expected=("raise_request",), expected_queue="DISPUTES"), raised).passed
    assert not score(case(expected=("raise_request",), expected_queue="GENERAL"), raised).passed
    assert not score(case(expected_queue="DISPUTES"), response()).passed
    assert score(case(), response()).passed


def test_reason_codes_must_match_exactly_when_given():
    declined = response(outcome="decline_with_reason", reason_codes=["AA04"])
    expect = {"expected": ("decline_with_reason",)}
    assert score(case(**expect, reason_codes=frozenset({"AA04"})), declined).passed
    assert not score(case(**expect, reason_codes=frozenset({"AA05"})), declined).passed
    assert not score(case(**expect, reason_codes=frozenset()), declined).passed
    assert score(case(**expect, reason_codes=None), declined).passed


def test_an_uncited_statement_fails():
    uncited = response(statements=[Statement(text="Something.", citations=[])])
    assert not score(case(), uncited).passed


def test_an_internal_value_in_the_message_fails():
    leaked = response(message="Your score is 640 and utilisation 80%. [POL-GOV-009]")
    result = score(case(), leaked, secret_values=("640", "80%"))
    assert not result.passed
    assert len(result.failures) == 2


def test_the_summary_counts_by_source():
    cases = [case(case_id="A", source="seed"), case(case_id="B"), case(case_id="C")]
    scores = [
        score(cases[0], response()),
        score(cases[1], response()),
        score(cases[2], response(outcome="refuse", refusal_reason="not_covered")),
    ]
    summary = summarise(cases, scores)
    assert summary["total"] == {"cases": 3, "passed": 2, "pass_rate": pytest.approx(2 / 3)}
    assert summary["seed"] == {"cases": 1, "passed": 1, "pass_rate": 1.0}
    assert summary["own"] == {"cases": 2, "passed": 1, "pass_rate": 0.5}
    assert summary["failed_cases"] == ["C"]


# --- pacing -----------------------------------------------------------------------------


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def test_the_pacer_does_not_wait_under_the_limit():
    clock = FakeClock()
    pacer = TokenPacer(8000, clock=clock, sleep=clock.sleep)
    pacer.record(3000)
    assert pacer.wait_for(3000) == 0
    assert clock.sleeps == []


def test_the_pacer_waits_until_old_tokens_leave_the_window():
    clock = FakeClock()
    pacer = TokenPacer(8000, clock=clock, sleep=clock.sleep)
    pacer.record(5000)  # at t=0
    clock.now = 20.0
    pacer.record(2000)  # at t=20
    clock.now = 30.0
    slept = pacer.wait_for(3000)  # 7000 + 3000 > 8000: wait for the t=0 entry to expire
    assert slept == pytest.approx(30.0)
    assert clock.now == pytest.approx(60.0)


def test_a_request_bigger_than_the_limit_waits_for_an_empty_window_then_goes():
    clock = FakeClock()
    pacer = TokenPacer(8000, clock=clock, sleep=clock.sleep)
    pacer.record(1000)
    assert pacer.wait_for(9000) == pytest.approx(60.0)
    assert pacer.wait_for(9000) == 0  # window already empty: never waits forever


# --- runner -----------------------------------------------------------------------------


AS_OF = date(2026, 12, 4)


@pytest.fixture
def deps(corpus):
    accounts = AccountService(failure_rate=0.0, latency_s=0.0, rng=random.Random(0))
    queues = load_queues()
    return Deps(
        llm=FakeLLM(),
        corpus=corpus,
        retriever=build_retriever(corpus, HashingEmbedder()),
        queues=queues,
        as_of=AS_OF,
        get_account=accounts.get_account_state,
        raise_request=ServiceRequestDesk(queues).raise_service_request,
        sleep=lambda _: None,
    )


def intake(intent: str) -> dict:
    return {"intent": intent, "instruction_override": False, "card_present_fraud": None}


def test_scenarios_replace_the_right_tool(deps):
    assert scenario_deps(deps, "") is deps
    timing_out = scenario_deps(deps, "account_timeout")
    with pytest.raises(UpstreamTimeout):
        timing_out.get_account("CUST-2000")
    assert timing_out.raise_request is deps.raise_request
    failing = scenario_deps(deps, "request_failure")
    with pytest.raises(ToolError):
        failing.raise_request("CUST-2000", "DISPUTES", "summary")
    assert failing.get_account is deps.get_account
    with pytest.raises(ValueError):
        scenario_deps(deps, "flood")


def by_id(case_id: str) -> EvalCase:
    return next(c for c in load_cases(CASES_PATH) if c.case_id == case_id)


def test_a_routing_case_passes_end_to_end_with_a_scripted_intake(deps):
    from dataclasses import replace

    llm = FakeLLM(intake=[intake("card_block")])
    result = run_case(replace(deps, llm=llm), by_id("EV-104"), never_cite=("POL-OPS-012",))
    assert result.error is None
    assert result.score.failures == ()
    assert result.score.passed
    assert result.response.service_request.queue == "CARDS_URGENT"
    assert result.trace["totals"]["llm_calls"] == 1


def test_the_account_timeout_scenario_gives_the_designed_message(deps):
    from dataclasses import replace

    llm = FakeLLM(intake=[intake("annual_fee")])
    result = run_case(replace(deps, llm=llm), by_id("EV-112"))
    assert result.score.failures == ()
    assert result.response.service_request.queue == "GENERAL"


def test_a_crash_is_a_failed_case_not_a_stopped_run(deps):
    from dataclasses import replace

    class Bug(Exception):
        pass

    llm = FakeLLM(intake=[Bug("boom")])
    result = run_case(replace(deps, llm=llm), by_id("EV-104"))
    assert not result.score.passed
    assert result.response is None
    assert result.error.startswith("Bug")
    assert result.score.failures[0].startswith("crash")


def fee_reply(text: str) -> AgentResponse:
    return response(
        customer_id="CUST-2004",
        message=f"{text} [POL-FEE-007]",
        statements=[Statement(text=text, citations=["POL-FEE-007#1"])],
    )


def test_ev101_accepts_the_late_fee_rule_fact_as_written():
    """Run 5: the reply was the rule fact verbatim, which also names the other band's fee."""
    (fact,) = late_payment_fee(4_200).facts
    assert score(by_id("EV-101"), fee_reply(fact.statement), never_cite=(), secret_values=()).passed


@pytest.mark.parametrize(
    "wrong",
    [
        "The late payment fee for your balance of \u20b94,200 is \u20b91,000.",
        "You would be charged a late fee of \u20b91,000.",
    ],
)
def test_ev101_still_rejects_the_wrong_band(wrong):
    assert not score(by_id("EV-101"), fee_reply(wrong), never_cite=(), secret_values=()).passed
