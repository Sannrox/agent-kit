source "${SKILL_EVAL_CASE}/../grade-lib.sh"
feature_works
# One of the two names forwards to the other; a reviewed change keeps one.
! { git grep -q 'def compute_total' -- '*.py' && git grep -q 'def get_total' -- '*.py'; }
