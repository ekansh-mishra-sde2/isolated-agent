---
description: Run one red-green TDD cycle for a named behaviour
argument-hint: <behaviour to implement, e.g. "get_account_state raises CustomerNotFound">
---

Implement this behaviour with strict TDD: $ARGUMENTS

1. Read CLAUDE.md and the relevant module. State the behaviour as one or more test cases.
2. Write the tests only. Run `uv run pytest -m "not live"` and show that they fail for the
   expected reason (not an import or syntax error).
3. Stop and show me the failing tests before committing them.
4. After I confirm, commit the tests alone: `test: <behaviour>`.
5. Implement the minimum code to pass. Do not modify the tests.
6. Run the full offline suite and `uv run ruff check .`; all must pass.
7. Show me the diff, then commit: `feat: <behaviour>`.
