# Requirements judge (LLM as a judge)

Audits this repository against the assignment's requirements and reports what is met, what is
missing, the loopholes, and an estimated score on the brief's rubric (Make 35 / Break 25 /
Deploy 20 / Scale 20, bar 3.0).

## Run it

```bash
.claude/judge/judge.sh
```

Add requirement files first (PDF, Markdown, text, or Word, which is converted to text):

```bash
.claude/judge/judge.sh ~/Downloads/new_requirements.pdf
```

Inside a Claude Code chat: `/judge`.

Result: `.claude/judge/reports/latest.md`. Each run keeps its own folder in
`.claude/judge/reports/<UTC time>/`: the report, `summary.json`, the prompt, the evidence pack
(tests, lint, git) and run metadata (model, turns, cost).

Exit code: `0` the bar is met with no critical loophole, `1` it is not, `2` the judge could not
run or finish.

## What it does

1. Copies any files you pass into `requirements/`.
2. Builds an evidence pack: `pytest -m "not live"`, `ruff check`, `ruff format --check`, the
   list of live tests (not run), git log and status. Caches and bytecode are off, so nothing in
   the repo changes. `JUDGE_SKIP_CHECKS=1` skips this step.
3. Starts `claude -p` as the `requirements-judge` agent (`.claude/agents/requirements-judge.md`)
   with only Read, Grep and Glob: no Bash, no Write or Edit, no MCP servers, no `.env`.
4. Checks the judge's numbers (coverage counts add up, weighted total matches the scores),
   prints a summary, and confirms `git status` is the same as before the run.

It never runs evals or live tests, so it uses no Groq quota and never touches
`evals/results/`.

## Settings

- `JUDGE_MODEL` (default `opus`)
- `JUDGE_MAX_BUDGET_USD`, a spend cap, for API-key billing
- `JUDGE_SKIP_CHECKS=1`

## Requirements in use

- `requirements/01_GenAI_LLM_Engineer_Brief.pdf`: the BusinessNext brief.
- `requirements/02_recruiter_email.md`: the recruiter's asks, taken from `.claude/context-1.md`.
  Replace it with the email's own text if you have it.

Everything here is under `.claude/`. `reports/` (evidence packs and reports) and
`requirements/` (the brief PDF) are working files; keep them out of commits unless you mean to
publish them.
