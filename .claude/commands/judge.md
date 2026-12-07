---
description: LLM-as-a-judge - audit the repo against the requirement files and report gaps and loopholes
argument-hint: [requirement files to add first, e.g. ~/Downloads/brief.pdf]
---

Judge this repository against its requirements. Do not change any file.

1. Run `bash .claude/judge/judge.sh $ARGUMENTS` in the background; it takes 5-15 minutes.
2. When it finishes, read `.claude/judge/reports/latest.md`.
3. Tell me: the verdict line (PASS/FAIL), coverage counts, the rubric scores and weighted
   total, every CRITICAL and HIGH loophole in one line each, and the first five items of the
   fix list. Link the full report.
4. If the script exited with 2, show its error output instead and stop.
