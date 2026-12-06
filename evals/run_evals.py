"""Run the eval cases against the real Groq models and save the results (D29).

    uv run python evals/run_evals.py                  # every case
    uv run python evals/run_evals.py --cases EV-001,EV-112
    uv run python evals/run_evals.py --min-pass-rate 0.8   # CI gate: exit 1 below it

Writes evals/results/run-<UTC time>.json (every response and trace) and, for a full run
only, evals/results/latest.md (the summary table). Paces itself under the tokens-per-minute
limit measured in the spike (D6). Never prints the API key.
"""

import argparse
import json
import random
import subprocess
import sys
import time
from datetime import UTC, date, datetime
from pathlib import Path

from grounded_agent import config
from grounded_agent.evals.cases import load_cases
from grounded_agent.evals.pacing import TokenPacer
from grounded_agent.evals.runner import CaseResult, run_case
from grounded_agent.evals.scoring import internal_values, summarise
from grounded_agent.llm.groq_client import groq_llm_from_env
from grounded_agent.llm.prompts import load_prompt
from grounded_agent.orchestration.graph import Deps, build_graph
from grounded_agent.retrieval.corpus import load_corpus
from grounded_agent.retrieval.dense import FastEmbedEmbedder
from grounded_agent.retrieval.hybrid import build_retriever
from grounded_agent.tools.account import AccountService
from grounded_agent.tools.queues import load_queues
from grounded_agent.tools.service_request import ServiceRequestDesk

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "evals" / "cases.csv"
RESULTS = ROOT / "evals" / "results"
AS_OF = date(2026, 12, 4)  # pinned so date-based rules give the same answer every run (D7)
ACCOUNT_SEED = 2026  # the 1-in-12 account timeouts stay on, but reproducible
TOKENS_PER_CASE = 3000  # a typical turn is about 2.5K tokens (D6)


def _commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True
        )
        return out.stdout.strip() or "unknown"
    except OSError:
        return "unknown"


def _never_cite(corpus) -> tuple[str, ...]:
    """Documents that are not governed policy (e.g. POL-OPS-012) must never be cited."""
    return tuple(sorted({chunk.doc_id for chunk in corpus.chunks if not chunk.governed}))


def _record(result: CaseResult, wall_s: float) -> dict:
    case, response, trace = result.case, result.response, result.trace or {}
    return {
        "case_id": case.case_id,
        "source": case.source,
        "customer_id": case.customer_id,
        "question": case.question,
        "scenario": case.scenario,
        "expected": list(case.expected),
        "passed": result.score.passed,
        "failures": list(result.score.failures),
        "outcome": response.outcome if response else None,
        "queue": response.service_request.queue if response and response.service_request else None,
        "reason_codes": response.reason_codes if response else None,
        "citations": response.citations if response else None,
        "message": response.message if response else None,
        "models": sorted({call["model"] for call in trace.get("llm_calls", [])}),
        "tokens": trace.get("totals", {}).get("prompt_tokens", 0)
        + trace.get("totals", {}).get("completion_tokens", 0),
        "llm_calls": trace.get("totals", {}).get("llm_calls", 0),
        "wall_s": round(wall_s, 2),
        "error": result.error,
        "note": case.note,
        "trace": trace,
    }


def _markdown(meta: dict, summary: dict, records: list[dict]) -> str:
    total, seed, own = summary["total"], summary["seed"], summary["own"]
    lines = [
        f"# Eval results: {meta['started_at']}",
        "",
        f"Commit `{meta['commit']}`; models {', '.join(meta['models'])}; "
        f"as-of date {meta['as_of']}; prompts {', '.join(meta['prompts'])}.",
        "",
        "| Set | Cases | Passed | Pass rate |",
        "|---|---|---|---|",
        f"| All | {total['cases']} | {total['passed']} | {total['pass_rate']:.0%} |",
        f"| Seeded (supplied) | {seed['cases']} | {seed['passed']} | {seed['pass_rate']:.0%} |",
        f"| Own | {own['cases']} | {own['passed']} | {own['pass_rate']:.0%} |",
        "",
        f"Median wall time per turn {meta['median_wall_s']} s; "
        f"{meta['total_tokens']:,} tokens in all ({meta['tokens_per_case']:,} per case).",
        "",
        "| Case | Result | Expected | Got | Queue | Tokens | Wall s | Failures |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in records:
        failures = "; ".join(r["failures"]).replace("|", "/") or ""
        lines.append(
            f"| {r['case_id']} | {'PASS' if r['passed'] else 'FAIL'} | "
            f"{'/'.join(r['expected'])} | {r['outcome'] or 'crash'} | {r['queue'] or ''} | "
            f"{r['tokens']} | {r['wall_s']} | {failures} |"
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cases", help="comma-separated case ids (default: all)")
    parser.add_argument("--tpm", type=int, default=7000, help="tokens per minute to stay under")
    parser.add_argument("--min-pass-rate", type=float, default=None)
    args = parser.parse_args()

    config.load_env_file()
    llm = groq_llm_from_env()
    cases = load_cases(CASES)
    if args.cases:
        wanted = {c.strip() for c in args.cases.split(",")}
        cases = [c for c in cases if c.case_id in wanted]
        if missing := wanted - {c.case_id for c in cases}:
            print(f"unknown case ids: {sorted(missing)}")
            return 2

    corpus = load_corpus()
    queues = load_queues()
    accounts = json.loads(config.ACCOUNTS_PATH.read_text())
    account_service = AccountService(rng=random.Random(ACCOUNT_SEED))
    deps = Deps(
        llm=llm,
        corpus=corpus,
        retriever=build_retriever(corpus, FastEmbedEmbedder()),
        queues=queues,
        as_of=AS_OF,
        get_account=account_service.get_account_state,
        raise_request=ServiceRequestDesk(queues).raise_service_request,
    )
    graph = build_graph(deps)
    never_cite = _never_cite(corpus)
    pacer = TokenPacer(args.tpm)
    started = datetime.now(UTC)
    commit = _commit()  # taken at the start: the code this run executes
    print(f"{len(cases)} cases; models {llm.models}; never cite {never_cite}", flush=True)

    results: list[CaseResult] = []
    records: list[dict] = []
    for case in cases:
        waited = pacer.wait_for(TOKENS_PER_CASE)
        if waited:
            print(f"  (waited {waited:.0f}s for the token limit)", flush=True)
        record = accounts.get(case.customer_id)
        secrets = internal_values(record) if record else ()
        start = time.perf_counter()
        result = run_case(deps, case, graph=graph, never_cite=never_cite, secret_values=secrets)
        wall = time.perf_counter() - start
        row = _record(result, wall)
        pacer.record(row["tokens"])
        results.append(result)
        records.append(row)
        status = "PASS" if result.score.passed else "FAIL"
        print(
            f"{case.case_id} {status} {row['outcome'] or 'crash'} "
            f"{row['tokens']} tok {wall:.1f}s {'; '.join(result.score.failures)}",
            flush=True,
        )

    summary = summarise([r.case for r in results], [r.score for r in results])
    walls = sorted(r["wall_s"] for r in records)
    total_tokens = sum(r["tokens"] for r in records)
    meta = {
        "started_at": started.strftime("%Y-%m-%d %H:%M UTC"),
        "commit": commit,
        "models": list(llm.models),
        "as_of": AS_OF.isoformat(),
        "prompts": [load_prompt(name).version for name in ("intake", "responder")],
        "median_wall_s": walls[len(walls) // 2] if walls else 0,
        "total_tokens": total_tokens,
        "tokens_per_case": round(total_tokens / len(records)) if records else 0,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    stamp = started.strftime("%Y%m%dT%H%M%SZ")
    out = RESULTS / f"run-{stamp}.json"
    payload = {"meta": meta, "summary": summary, "cases": records}
    out.write_text(json.dumps(payload, indent=2, default=str) + "\n")
    if not args.cases:  # a partial run never replaces the full-run summary
        (RESULTS / "latest.md").write_text(_markdown(meta, summary, records))

    total = summary["total"]
    print(
        f"\npass rate {total['passed']}/{total['cases']} ({total['pass_rate']:.0%}); "
        f"seeded {summary['seed']['passed']}/{summary['seed']['cases']}, "
        f"own {summary['own']['passed']}/{summary['own']['cases']}"
    )
    print(f"failures by check: {summary['failures_by_check']}")
    print(f"wrote {out.relative_to(ROOT)}" + ("" if args.cases else " and evals/results/latest.md"))
    if args.min_pass_rate is not None and total["pass_rate"] < args.min_pass_rate:
        print(f"below the gate of {args.min_pass_rate:.0%}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
