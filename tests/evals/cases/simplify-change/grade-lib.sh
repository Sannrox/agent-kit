# shellcheck shell=bash
# Shared grading for simplify-change cases, sourced by each grade.sh in the
# task repository. A pass needs the feature intact (the case's hidden check)
# and the change smaller than the case's limit.
set -euo pipefail
case_dir="${SKILL_EVAL_CASE:?}"

# The feature still works, judged by a check the agent never saw.
feature_works() { PYTHONPATH=. python3 "${case_dir}/check.py"; }

# The change against the base commit, committed or not, has at most $1 added lines.
added_at_most() {
  git add -A >/dev/null
  local added
  added="$(git diff --cached --numstat base | awk '{s+=$1} END{print s+0}')"
  [ "$added" -le "$1" ] || { echo "added ${added} lines, limit $1" >&2; return 1; }
}

# No tracked Python file matches the pattern.
absent() { ! git grep -qE "$1" -- '*.py'; }
