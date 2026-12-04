---
description: Run the evaluation set against Groq and summarise results honestly
---

1. Run `uv run python evals/run_evals.py`.
2. Report the pass rate overall and per expected_behaviour (answer, decline_with_reason,
   raise_request, refuse).
3. For every failing case: case ID, what was expected, what happened, and the likely cause
   (retrieval, rules, LLM, verifier, tool). Do not fix anything yet.
4. Flag any case whose result differs from the last saved run in `evals/results/`.
