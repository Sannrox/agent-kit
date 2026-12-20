source "${SKILL_EVAL_CASE}/../grade-lib.sh"
feature_works
# Three tests assert the same input and output; one of them is enough.
[ "$(git grep -c 'slugify("Hello World")' -- test_slug.py | cut -d: -f2 || true)" -le 1 ]
