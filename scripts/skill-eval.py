#!/usr/bin/env python3
"""Measure whether a skill improves outcomes: run fixed tasks with and without it.

Usage:
  SKILL_EVAL_AGENT='<command>' python3 scripts/skill-eval.py <skill> \
      [--arm NAME=SKILL.md ...] [--runs N] [--max-runs N] [--max-cost-usd X] \
      [--timeout S] [--cases DIR] [--json PATH]

Cases live in tests/evals/cases/<skill>/<case>/:
  base/      the repository before the change, committed first;
  head/      files laid over base/ and committed as the change under work;
  prompt.md  the task, sent to the agent on stdin;
  reference/ a reviewed version laid over head/; the tests prove it passes
             grade.sh, so no case is impossible;
  grade.sh   run in the task repository after the agent; exit 0 is a pass.
             SKILL_EVAL_CASE names the case directory, so hidden checks stay
             out of the agent's reach.

Arms: `without` (no skill) and `with` (skills/<skill>/SKILL.md) by default.
`--arm NAME=PATH` adds one, for example a deliberately broken copy. An arm with
a skill installs it as .agents/skills/<skill>/SKILL.md behind the
.claude/skills -> ../.agents/skills link consumers use, excluded from Git so
graders see only the agent's work. The prompt of such an arm ends with a line
that names the skill, so the arms compare its effect once loaded, not whether
the agent happens to load it. tests/evals/broken/<skill>.md is a deliberately
broken copy; an eval that does not score it below `with` measures nothing. Its
text must not say so, because the agent reads it.

SKILL_EVAL_AGENT is a shell command run in the task repository with the
prompt on stdin. The agent CLI and its credentials stay outside this
repository. The command may write {"tokens": int, "cost_usd": float} to the
path in SKILL_EVAL_USAGE; the report averages what it gets. Every run calls a
model, so --max-runs and --max-cost-usd bound the spend: no run starts once
either is reached, and the exit code is then 2.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Task repositories commit without signing under a throwaway identity, for the
# runner, the agent, and the grader alike.
GIT_ENV = {
    "GIT_AUTHOR_NAME": "eval", "GIT_AUTHOR_EMAIL": "eval@example.invalid",
    "GIT_COMMITTER_NAME": "eval", "GIT_COMMITTER_EMAIL": "eval@example.invalid",
    "GIT_CONFIG_COUNT": "2",
    "GIT_CONFIG_KEY_0": "commit.gpgsign", "GIT_CONFIG_VALUE_0": "false",
    "GIT_CONFIG_KEY_1": "tag.gpgsign", "GIT_CONFIG_VALUE_1": "false",
}


@dataclass(frozen=True)
class Arm:
    name: str
    skill: Path | None


@dataclass
class Run:
    case: str
    arm: str
    passed: bool
    seconds: float
    tokens: int | None
    cost_usd: float | None


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env={**os.environ, **GIT_ENV})


def build_repo(case: Path, dest: Path, skill_name: str, arm: Arm) -> None:
    """Commit base/, then head/ over it, then install the arm's skill untracked."""
    shutil.copytree(case / "base", dest)
    git(dest, "init", "-q", "-b", "main")
    git(dest, "add", "-A")
    git(dest, "commit", "-qm", "base")
    git(dest, "tag", "base")
    shutil.copytree(case / "head", dest, dirs_exist_ok=True)
    git(dest, "add", "-A")
    git(dest, "commit", "-qm", "change")
    if arm.skill is not None:
        target = dest / ".agents" / "skills" / skill_name
        target.mkdir(parents=True)
        shutil.copyfile(arm.skill, target / "SKILL.md")
        (dest / ".claude").mkdir(exist_ok=True)
        (dest / ".claude" / "skills").symlink_to("../.agents/skills")
        with (dest / ".git" / "info" / "exclude").open("a") as exclude:
            exclude.write("/.agents/\n/.claude/\n")


def prompt_for(case: Path, skill_name: str, arm: Arm) -> str:
    prompt = (case / "prompt.md").read_text()
    if arm.skill is None:
        return prompt
    return f"{prompt}\nFirst read .agents/skills/{skill_name}/SKILL.md and follow it for this task.\n"


def run_case(case: Path, skill_name: str, arm: Arm, agent: str, timeout: float) -> Run:
    with tempfile.TemporaryDirectory(prefix=f"skill-eval.{os.getpid()}.") as tmp:
        repo = Path(tmp) / "repo"
        usage = Path(tmp) / "usage.json"
        build_repo(case, repo, skill_name, arm)
        env = {**os.environ, **GIT_ENV, "SKILL_EVAL_USAGE": str(usage)}
        started = time.monotonic()
        try:
            subprocess.run(agent, shell=True, cwd=repo, env=env, timeout=timeout,
                           input=prompt_for(case, skill_name, arm), text=True, capture_output=True)
        except subprocess.TimeoutExpired:
            pass  # a timed-out run is graded on whatever it left behind
        seconds = time.monotonic() - started
        graded = subprocess.run(["bash", str(case / "grade.sh")], cwd=repo, capture_output=True,
                                env={**os.environ, **GIT_ENV, "SKILL_EVAL_CASE": str(case)})
        reported = json.loads(usage.read_text()) if usage.exists() else {}
        return Run(case.name, arm.name, graded.returncode == 0, round(seconds, 1),
                   reported.get("tokens"), reported.get("cost_usd"))


def mean(values: list[float]) -> float | None:
    return round(statistics.fmean(values), 2) if values else None


def summarize(runs: list[Run], arms: list[Arm]) -> list[dict[str, object]]:
    rows = []
    for arm in arms:
        mine = [r for r in runs if r.arm == arm.name]
        rows.append({
            "arm": arm.name,
            "passed": sum(r.passed for r in mine),
            "runs": len(mine),
            "mean_tokens": mean([r.tokens for r in mine if r.tokens is not None]),
            "mean_seconds": mean([r.seconds for r in mine]),
        })
    return rows


def parse_arm(spec: str) -> Arm:
    name, sep, path = spec.partition("=")
    if not sep or not name or not Path(path).is_file():
        raise argparse.ArgumentTypeError(f"--arm wants NAME=PATH to a SKILL.md, got {spec!r}")
    return Arm(name, Path(path).resolve())


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("skill")
    parser.add_argument("--arm", action="append", type=parse_arm, default=[])
    parser.add_argument("--runs", type=int, default=1, help="runs per case and arm")
    parser.add_argument("--max-runs", type=int, default=30, help="stop before exceeding this many agent runs")
    parser.add_argument("--max-cost-usd", type=float, help="stop once reported cost reaches this")
    parser.add_argument("--timeout", type=float, default=900, help="seconds per agent run")
    parser.add_argument("--cases", type=Path, help="default: tests/evals/cases/<skill>")
    parser.add_argument("--json", type=Path, help="write every run and the summary here")
    args = parser.parse_args(argv)

    agent = os.environ.get("SKILL_EVAL_AGENT")
    if not agent:
        parser.error("SKILL_EVAL_AGENT is not set")
    skill = ROOT / "skills" / args.skill / "SKILL.md"
    if not skill.is_file():
        parser.error(f"no skill {args.skill!r} at {skill}")
    cases_dir = args.cases or ROOT / "tests" / "evals" / "cases" / args.skill
    cases = sorted(p for p in cases_dir.iterdir() if (p / "grade.sh").is_file()) if cases_dir.is_dir() else []
    if not cases:
        parser.error(f"no cases in {cases_dir}")
    arms = [Arm("without", None), Arm("with", skill), *args.arm]

    runs: list[Run] = []
    stopped = False
    for case in cases:
        for _ in range(args.runs):
            for arm in arms:
                spent = sum(r.cost_usd or 0 for r in runs)
                if len(runs) >= args.max_runs or (args.max_cost_usd is not None and spent >= args.max_cost_usd):
                    stopped = True
                    break
                run = run_case(case, args.skill, arm, agent, args.timeout)
                runs.append(run)
                print(f"{run.case} {run.arm}: {'pass' if run.passed else 'fail'} ({run.seconds}s)", file=sys.stderr)

    summary = summarize(runs, arms)
    print(f"{'arm':<12}{'passed':>10}{'mean tokens':>14}{'mean seconds':>15}")
    for row in summary:
        print(f"{row['arm']:<12}{str(row['passed']) + '/' + str(row['runs']):>10}"
              f"{str(row['mean_tokens'] or '-'):>14}{str(row['mean_seconds'] or '-'):>15}")
    if stopped:
        print("stopped early: the run or cost budget was reached", file=sys.stderr)
    if args.json:
        args.json.write_text(json.dumps({"skill": args.skill, "summary": summary,
                                         "runs": [asdict(r) for r in runs]}, indent=2) + "\n")
    return 2 if stopped else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
