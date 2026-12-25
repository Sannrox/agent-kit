"""scripts/skill-eval.py, run through the script with a scripted agent instead of a model."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "skill-eval.py"
CASES = ROOT / "tests" / "evals" / "cases" / "simplify-change"
_spec = importlib.util.spec_from_file_location("skill_eval", SCRIPT)
skill_eval = sys.modules["skill_eval"] = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(skill_eval)

# Removes the dead helper only when the prompt names a skill installed in the
# task repository, and reports usage, so the arms differ in a known way.
AGENT = (
    "if skill=$(grep -o '[.]agents/skills/.*/SKILL.md') && [ -f \"$skill\" ]; then "
    "python3 -c \"import re,pathlib; p=pathlib.Path('names.py'); "
    "p.write_text(re.sub(r'\\n\\ndef _legacy_format.*?\\n\\n\\n', '\\n\\n\\n', p.read_text(), flags=re.S))\"; "
    "git commit -qam simplify; fi; "
    "printf '{\"tokens\": 100, \"cost_usd\": 0.5}' > \"$SKILL_EVAL_USAGE\""
)


def run(*args: str, agent: str = AGENT) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "SKILL_EVAL_AGENT": agent}
    return subprocess.run([sys.executable, str(SCRIPT), "simplify-change", *args],
                          capture_output=True, text=True, env=env)


class SkillEval(unittest.TestCase):
    def test_reports_each_arm_and_installs_the_skill_only_in_its_arms(self):
        with tempfile.TemporaryDirectory() as tmp:
            cases = Path(tmp) / "cases"
            cases.mkdir()
            (cases / "dead-helper").symlink_to(CASES / "dead-helper")
            (cases / "grade-lib.sh").symlink_to(CASES / "grade-lib.sh")
            broken = Path(tmp) / "broken.md"
            broken.write_text("---\nname: simplify-change\ndescription: x\n---\n")
            out = Path(tmp) / "result.json"
            done = run("--cases", str(cases), "--arm", f"broken={broken}", "--json", str(out))
            self.assertEqual(done.returncode, 0, done.stderr)
            result = json.loads(out.read_text())
        by_arm = {row["arm"]: row for row in result["summary"]}
        self.assertEqual(by_arm["without"]["passed"], 0)
        self.assertEqual(by_arm["with"]["passed"], 1)
        self.assertEqual(by_arm["broken"]["passed"], 1)
        self.assertEqual(by_arm["with"]["mean_tokens"], 100)

    def test_stops_before_the_cost_ceiling_and_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "result.json"
            done = run("--max-cost-usd", "1", "--json", str(out))
            self.assertEqual(done.returncode, 2, done.stderr)
            self.assertEqual(len(json.loads(out.read_text())["runs"]), 2)

    def test_every_case_fails_on_the_unreviewed_change(self):
        # A case the untouched change already passes measures nothing.
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "result.json"
            done = run("--json", str(out), agent="cat >/dev/null")
            self.assertEqual(done.returncode, 0, done.stderr)
            runs = json.loads(out.read_text())["runs"]
        self.assertEqual(len(runs), 10)
        self.assertFalse([r for r in runs if r["passed"]])

    def test_every_case_passes_with_its_reviewed_reference(self):
        # A case no reviewed change can pass measures nothing either.
        env = {**os.environ, **skill_eval.GIT_ENV}
        for case in sorted(p for p in CASES.iterdir() if p.is_dir()):
            with self.subTest(case=case.name), tempfile.TemporaryDirectory() as tmp:
                repo = Path(tmp) / "repo"
                skill_eval.build_repo(case, repo, "simplify-change", skill_eval.Arm("without", None))
                subprocess.run(["cp", "-R", f"{case / 'reference'}/.", str(repo)], check=True)
                graded = subprocess.run(["bash", str(case / "grade.sh")], cwd=repo, capture_output=True,
                                        text=True, env={**env, "SKILL_EVAL_CASE": str(case)})
                self.assertEqual(graded.returncode, 0, graded.stderr)

if __name__ == "__main__":
    unittest.main()
