#!/usr/bin/env bash
# LLM-as-a-judge: audits this repository against the requirement files in
# .claude/judge/requirements/ using the requirements-judge agent (.claude/agents/).
#
# It changes nothing in the repository. The judge gets only Read, Grep and Glob: no Bash, no
# Write or Edit, no MCP servers. Tests and lint are run here, before the judge starts, with
# caches and bytecode turned off, and their output is handed to the judge as an evidence pack.
# Everything this writes goes under .claude/judge/ (requirements/ and reports/).
#
# Usage:
#   .claude/judge/judge.sh                   # judge against everything in requirements/
#   .claude/judge/judge.sh ~/Downloads/x.pdf # copy files into requirements/ first, then judge
#
# Environment (all optional):
#   JUDGE_MODEL=opus           model alias or id for the judge
#   JUDGE_MAX_BUDGET_USD=5     stop the judge past this spend (API-key billing)
#   JUDGE_SKIP_CHECKS=1        do not run tests and lint for the evidence pack
#
# Exit codes: 0 rubric bar met and no critical loophole · 1 not met, or a critical loophole ·
#             2 the judge could not run or finish.

set -euo pipefail

JUDGE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$JUDGE_DIR/../.." && pwd)"
REQ_DIR="$JUDGE_DIR/requirements"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
RUN_DIR="$JUDGE_DIR/reports/$STAMP"
EVIDENCE="$RUN_DIR/evidence"
cd "$REPO"

command -v claude >/dev/null || { echo "judge: the claude CLI is not on PATH" >&2; exit 2; }
command -v python3 >/dev/null || { echo "judge: python3 is not on PATH" >&2; exit 2; }
[ -f "$REPO/.claude/agents/requirements-judge.md" ] || {
  echo "judge: .claude/agents/requirements-judge.md is missing" >&2; exit 2; }
mkdir -p "$REQ_DIR" "$EVIDENCE"

# 1. Add requirement files given on the command line.
for f in "$@"; do
  [ -f "$f" ] || { echo "judge: not a file: $f" >&2; exit 2; }
  cp "$f" "$REQ_DIR/"
  echo "judge: added $(basename "$f") to .claude/judge/requirements/"
done

# 2. List the requirements; Word-style files are converted to text for this run only.
REQ_LIST=""
REQ_COUNT=0
while IFS= read -r f; do
  case "$f" in
    *.docx|*.doc|*.rtf|*.odt)
      if command -v textutil >/dev/null; then
        mkdir -p "$RUN_DIR/converted"
        out="$RUN_DIR/converted/$(basename "${f%.*}").txt"
        textutil -convert txt -output "$out" "$f"
        f="$out"
      else
        echo "judge: skipping $f (convert it to .txt or .pdf first)" >&2
        continue
      fi
      ;;
  esac
  REQ_LIST="$REQ_LIST
- $f"
  REQ_COUNT=$((REQ_COUNT + 1))
done < <(find "$REQ_DIR" -type f ! -name '.*' | sort)

if [ "$REQ_COUNT" -eq 0 ]; then
  echo "judge: no requirement files. Put them in .claude/judge/requirements/ or pass them as arguments." >&2
  exit 2
fi
echo "judge: $REQ_COUNT requirement file(s)"

# 3. Evidence pack. Nothing here writes to tracked files: no pytest cache, no bytecode,
#    no ruff cache, no lockfile update. Live (Groq) tests and evals are never run.
git status --porcelain > "$RUN_DIR/git_status_before.txt"
{
  echo "commit: $(git rev-parse --short HEAD) ($(git log -1 --format=%cd --date=iso))"
  echo "branch: $(git rev-parse --abbrev-ref HEAD)"
  echo "captured: $STAMP (UTC)"
} > "$EVIDENCE/00_run_info.txt"
git log --oneline -n 80 > "$EVIDENCE/git_log.txt"
git status --short > "$EVIDENCE/git_status.txt"
git ls-files > "$EVIDENCE/git_ls_files.txt"

run_check() { # name, command...
  local name="$1"; shift
  local rc=0
  echo "\$ $*" > "$EVIDENCE/$name.txt"
  PYTHONDONTWRITEBYTECODE=1 "$@" >> "$EVIDENCE/$name.txt" 2>&1 || rc=$?
  echo "[exit code: $rc]" >> "$EVIDENCE/$name.txt"
  echo "judge: $name -> exit $rc"
}
if [ "${JUDGE_SKIP_CHECKS:-0}" = "1" ]; then
  echo "Tests and lint were not run for this judgement (JUDGE_SKIP_CHECKS=1)." \
    > "$EVIDENCE/checks_skipped.txt"
else
  run_check pytest_offline uv run --frozen pytest -m "not live" -q -rs -p no:cacheprovider
  run_check pytest_live_collected uv run --frozen pytest -m live --collect-only -q -p no:cacheprovider
  run_check ruff_check uv run --frozen ruff check --no-cache .
  run_check ruff_format uv run --frozen ruff format --check --no-cache .
fi

# 4. Run the judge.
PROMPT="Judge this repository against its requirements, following your instructions.

Repository root: $REPO
Today's date: $(date +%Y-%m-%d)

Requirement files (read every one in full):$REQ_LIST

Evidence pack captured just before you started (read every file): $EVIDENCE/
$(ls -1 "$EVIDENCE" | sed 's/^/- /')

Reply with the report only."
printf '%s\n' "$PROMPT" > "$RUN_DIR/prompt.txt"

BUDGET_ARGS=()
if [ -n "${JUDGE_MAX_BUDGET_USD:-}" ]; then
  BUDGET_ARGS=(--max-budget-usd "$JUDGE_MAX_BUDGET_USD")
fi

echo "judge: judging with ${JUDGE_MODEL:-opus}; this usually takes 5-15 minutes"
set +e
printf '%s\n' "$PROMPT" | claude -p \
  --agent requirements-judge \
  --model "${JUDGE_MODEL:-opus}" \
  --tools "Read,Grep,Glob" \
  --allowedTools "Read,Grep,Glob" \
  --disallowedTools "Read(./.env)" "Read(./.env.*)" \
  --permission-mode dontAsk \
  --strict-mcp-config \
  --no-session-persistence \
  --output-format stream-json --verbose \
  ${BUDGET_ARGS[@]+"${BUDGET_ARGS[@]}"} \
  | python3 "$JUDGE_DIR/judge_stream.py" --run-dir "$RUN_DIR" --latest "$JUDGE_DIR/reports/latest.md"
CODES=("${PIPESTATUS[@]}")
set -e
CLAUDE_RC="${CODES[1]}"
JUDGE_RC="${CODES[2]}"
if [ "$CLAUDE_RC" -ne 0 ] && [ "$JUDGE_RC" -ne 2 ]; then
  echo "judge: claude exited with $CLAUDE_RC" >&2
  JUDGE_RC=2
fi

# 5. Prove the run left the repository as it found it.
if git status --porcelain | diff -q "$RUN_DIR/git_status_before.txt" - >/dev/null; then
  echo "  Repository unchanged by this run (git status is the same as before)."
else
  echo "  WARNING: git status changed during the run:" >&2
  git status --porcelain | diff "$RUN_DIR/git_status_before.txt" - >&2 || true
fi
exit "$JUDGE_RC"
