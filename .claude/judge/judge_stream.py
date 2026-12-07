"""Reads `claude -p --output-format stream-json` from stdin for one judge run.

Prints each tool call as a progress line, saves the judge's final report, checks the JSON
summary at its end (coverage counts add up, weighted total matches the scores) and prints a
one-screen result.

Exit code: 0 the bar is met and there is no critical loophole; 1 it is not; 2 the judge did not
finish or its report has no usable summary. Standard library only (runs on macOS python3 3.9).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

COVERAGE = ("met", "met_by_argument", "partial", "not_met", "unverifiable")
SEVERITIES = ("critical", "high", "medium", "low")


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def describe(tool: dict) -> str:
    args = tool.get("input") or {}
    target = args.get("file_path") or args.get("pattern") or args.get("path") or ""
    return f"{tool.get('name', '?')} {target}".strip()


def read_stream(stream) -> tuple[dict | None, dict]:
    """Returns (the final result event, run info), logging tool calls as they happen."""
    start = time.monotonic()
    steps = 0
    info: dict = {}
    result = None
    for line in stream:
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        kind = event.get("type")
        if kind == "system" and event.get("subtype") == "init":
            info["model"] = event.get("model")
            info["tools"] = event.get("tools")
            log(f"  judge model: {info['model']} · tools: {', '.join(info['tools'] or [])}")
        elif kind == "assistant":
            for block in (event.get("message") or {}).get("content") or []:
                if block.get("type") == "tool_use":
                    steps += 1
                    elapsed = int(time.monotonic() - start)
                    log(f"  [{elapsed:>4}s] {steps:>3}. {describe(block)}")
        elif kind == "result":
            result = event
    info["tool_calls"] = steps
    return result, info


def last_json_block(report: str) -> dict | None:
    blocks = re.findall(r"```json\s*\n(.*?)\n```", report, flags=re.DOTALL)
    if not blocks:
        return None
    try:
        return json.loads(blocks[-1])
    except json.JSONDecodeError:
        return None


def check_summary(summary: dict) -> list[str]:
    """Deterministic checks on the judge's own arithmetic."""
    problems = []
    try:
        counted = sum(int(summary.get(k) or 0) for k in COVERAGE)
        total = int(summary.get("requirements_total") or 0)
        if counted != total:
            problems.append(f"coverage counts add up to {counted}, not {total}")
        weights = summary.get("weights") or {}
        scores = summary.get("scores") or {}
        if weights and scores:
            missing = sorted(set(weights) ^ set(scores))
            if missing:
                problems.append(f"weights and scores name different dimensions: {missing}")
            else:
                recomputed = round(sum(weights[d] * scores[d] for d in weights), 2)
                stated = summary.get("weighted_total")
                if stated is None or abs(recomputed - float(stated)) > 0.011:
                    problems.append(f"weighted total is {recomputed}, judge said {stated}")
                    summary["weighted_total"] = recomputed
                bar = summary.get("bar")
                if bar is not None:
                    summary["passes_bar"] = recomputed >= float(bar)
    except (TypeError, ValueError, KeyError) as exc:
        problems.append(f"summary is malformed: {exc}")
    return problems


def verdict(summary: dict) -> bool:
    loopholes = summary.get("loopholes") or {}
    critical = int(loopholes.get("critical") or 0)
    if summary.get("passes_bar") is None:
        return critical == 0 and int(summary.get("not_met") or 0) == 0
    return bool(summary["passes_bar"]) and critical == 0


def print_summary(summary: dict, ok: bool, report_path: Path) -> None:
    loopholes = summary.get("loopholes") or {}
    scores = summary.get("scores") or {}
    log("")
    log(f"Judge verdict: {'PASS' if ok else 'FAIL'}")
    log(
        f"  Requirements: {summary.get('requirements_total')} total · "
        + " · ".join(f"{summary.get(k)} {k.replace('_', ' ')}" for k in COVERAGE)
    )
    if scores:
        parts = " · ".join(f"{d} {s}" for d, s in scores.items())
        log(f"  Rubric: {parts}  ->  {summary.get('weighted_total')} (bar {summary.get('bar')})")
    log("  Loopholes: " + " · ".join(f"{loopholes.get(s, 0)} {s}" for s in SEVERITIES))
    log(f"  Report: {report_path}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--latest", required=True, type=Path)
    args = parser.parse_args()

    result, info = read_stream(sys.stdin)
    meta_path = args.run_dir / "run_meta.json"
    if result is None:
        log("judge: claude ended without a result (see the output above)")
        meta_path.write_text(json.dumps(info, indent=2))
        return 2

    info.update(
        {
            k: result.get(k)
            for k in ("subtype", "is_error", "num_turns", "duration_ms", "total_cost_usd", "usage")
        }
    )
    denials = result.get("permission_denials") or []
    info["permission_denials"] = denials
    if denials:
        log(f"  note: {len(denials)} tool call(s) were refused (the judge is read-only)")

    report = (result.get("result") or "").strip()
    if result.get("is_error") or result.get("subtype") != "success" or not report:
        meta_path.write_text(json.dumps(info, indent=2))
        log(f"judge: run did not finish ({result.get('subtype')}): {report[:500]}")
        return 2

    report_path = args.run_dir / "report.md"
    report_path.write_text(report + "\n")
    args.latest.write_text(report + "\n")

    summary = last_json_block(report)
    if summary is None:
        meta_path.write_text(json.dumps(info, indent=2))
        log(f"judge: the report has no JSON summary block. Report: {report_path}")
        return 2

    problems = check_summary(summary)
    info["summary_problems"] = problems
    for problem in problems:
        log(f"  check: {problem} (corrected where possible)")
    (args.run_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    meta_path.write_text(json.dumps(info, indent=2))

    ok = verdict(summary)
    print_summary(summary, ok, report_path)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
