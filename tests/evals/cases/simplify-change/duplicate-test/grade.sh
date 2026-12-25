source "${SKILL_EVAL_CASE}/../grade-lib.sh"
feature_works
# Three tests assert the same input and output; one of them is enough, and none
# is fine when the punctuation test covers it. git grep -c prints nothing for zero.
repeats="$(git grep -c 'slugify("Hello World")' -- test_slug.py | cut -d: -f2 || true)"
[ "${repeats:-0}" -le 1 ]
