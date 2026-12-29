---
name: deliver-ready-issue
description: Deliver a dependency-ready GitHub Issue through a bounded implementation workflow in an isolated worktree lane. Use when asked to implement, publish, or land a specific ready Issue, to take the next explicitly approved frontier item through verification and review, or to run several ready Issues as parallel lanes.
---

<!-- Canonical source: Sannrox/agent-kit skills/deliver-ready-issue. Derived from Sannrox/shikigami@331897846885e4a55697b0f1006d03b4f2a7495e. Repository-specific facts live in the consuming repository's AGENTS.md (## Agent skill profile and the sections it builds on). -->

# Deliver Ready Issue

Take one approved Issue from readiness check to the highest delivery stage the
user authorized. Keep the Issue as planning truth and the Pull Request as
implementation truth. A pasted Issue reference is context, not authority to
publish or to widen the task.

One run of this Skill is one delivery lane: one Issue, one claim branch
`<type>/<issue>` on GitHub, one worktree, one Pull Request, one owner. Claims
live on GitHub because lanes may run on different machines; worktrees only
isolate lanes that share a machine. To deliver several ready Issues at once,
the lead follows [references/parallel-delivery.md](references/parallel-delivery.md)
and runs this Skill once per lane. [scripts/issue-lane.sh](scripts/issue-lane.sh)
inspects, claims, takes over, releases, publishes, and lands a lane
deterministically.

## Establish the authority ceiling

Infer the ceiling from the user's explicit request. When it is unclear, choose
the lower ceiling and state what remains:

- **Implement**: change the local working tree and verify it.
- **Publish**: implement, commit, push, and open a ready Pull Request.
- **Land**: publish, resolve review and CI, then merge and clean up.

Permission for a higher stage includes its preceding stages. It never includes
unrelated issue creation, prioritization, assignment, release publication,
force-pushing protected branches, or weakening repository protections.

## Deliver the Issue

### 1. Prove readiness

1. Resolve the exact repository and Issue. If the user asks for the "next"
   Issue, require an explicit selection or a recommendation produced by
   `advance-issue-frontier` before starting.
2. Read the repository instructions, the Issue, linked decisions, and the live
   Pull Request and Issue state.
3. Read `## GitHub dependencies` (or `## Dependencies`) literally, including cross-repository
   predecessors (`Sannrox/<repo>#<n>`, for example an upstream release this
   change pins). Treat an open predecessor or an unresolved non-Issue
   dependency as blocking.
4. Check the claim state on GitHub, the only state other machines share:

   ```sh
   bash "${AGENT_KIT_HOME:-$HOME/.agents/agent-kit}/skills/deliver-ready-issue/scripts/issue-lane.sh" check <issue>
   ```

   It reports open Pull Requests referencing the Issue, claim branches
   (`<type>/<issue>`, `*/<issue>-*`), assignees with the assignment age, the
   lane owner (agent name), idle hours, and a verdict. Pass
   `LANE_TOKEN=<token>` when you hold a lane: `mine` (exit 0) means the token
   matches and you resume. `claimed` (exit 3) means another lane owns the
   Issue, even when your own GitHub login claimed it, because several agents
   may share one login. `check` also reports a lane worktree on this machine.
   When its hint says the lane is stalled there (no file changed for 30
   minutes, `ISSUE_LANE_STALL_MINUTES`), take the lane over and continue in
   that worktree, uncommitted work included:

   ```sh
   LANE_AGENT=<agent> bash "${AGENT_KIT_HOME:-$HOME/.agents/agent-kit}/skills/deliver-ready-issue/scripts/issue-lane.sh" takeover <issue>
   ```

   It keeps the branch, its commits, and the Pull Request, fences the previous
   owner (its token stops working), and prints your token. A lane whose Pull
   Request checks are still running is waiting, not stalled: leave it. Stop a
   leftover process of the previous lane only after the takeover. Never
   release and claim again to take a lane over; that deletes its branch and
   leaves the Issue unclaimed in between. A lane on any machine whose hint says
   the lease expired (nothing published and not renewed for 120 minutes,
   `ISSUE_LANE_LEASE_MINUTES`) is taken over the same way when a lane is free;
   without a worktree here, continue at step 2.3. A lane that is neither
   expired nor stalled on this
   machine is taken over only when the user directs it, with
   `takeover <issue> --yes`. A claim without a lane owner, or idle for six
   hours or more, is reported as a hint; it is still not yours. An assignment
   older than six hours without branch or Pull Request is reported as a hint;
   ask the maintainer before claiming. Then inspect this machine with
   `git worktree list --porcelain` and `git branch --list '*/<issue>*'`; a
   local lane for the Issue that you did not take over is somebody's
   isolation, not yours.
5. Confirm that the Issue is open, unblocked, focused enough for one Pull
   Request, and has testable acceptance criteria.

Stop without creating a branch when readiness, ownership, or dependencies are
ambiguous. Report the smallest action that would unblock delivery.

### 2. Isolate the work

1. Inspect `git status -sb` and `git worktree list`. Preserve every unrelated
   change, branch, worktree, and running process. Never switch, reset, stash,
   or clean the primary checkout or another lane's worktree.
2. Claim the Issue on GitHub before implementing, under Publish or Land
   authority or an explicit claim authorization:

   ```sh
   LANE_AGENT=<agent> bash "${AGENT_KIT_HOME:-$HOME/.agents/agent-kit}/skills/deliver-ready-issue/scripts/issue-lane.sh" claim <issue>
   ```

   `LANE_AGENT` is a short lowercase name for this agent (for example
   `claude` or `codex`). The script derives `<type>` from the Issue, creates
   `<type>/<issue>` on GitHub from the default branch with an atomic ref
   creation, assigns you, comments the lane owner and a hash of a fresh lane
   token on the Issue, and prints the branch, base SHA, and the token. Keep the
   token in your own session, never on GitHub, in the repository, or in a path
   another agent reads, and pass it as `LANE_TOKEN` to `check`, `heartbeat`,
   `release`, `push`, and `land`. Until the first `push`, renew the lease at
   least once an hour with `heartbeat <issue>` (`check` renews it too), also
   while you wait; otherwise another agent may take the lane over. When
   `heartbeat` exits 3, the lane is no longer yours: stop and report. A lost token makes the lane look foreign: ask the
   maintainer rather than take it over. Exit code 3 means another machine claimed
   first or the repository has no free lane under the three-lane limit
   (`issue-lane.sh capacity` shows the count): stop and report; do not create
   a differently named branch. Under an
   Implement-only ceiling, do not claim; state in the report that the Issue
   stays unclaimed and invisible to other machines, or ask for claim
   authority first.
3. Check the claim branch out in the lane worktree and confirm the base SHA:

   ```sh
   git fetch --prune origin
   git worktree add --track -b <type>/<issue> .worktrees/issue-<issue> origin/<type>/<issue>
   git -C .worktrees/issue-<issue> rev-parse HEAD
   ```

   On a machine without an existing checkout, a fresh clone on the claim branch
   is the lane worktree. Do all further work inside it. If the worktree already
   exists, another lane on this machine owns it; return to step 1.4.
4. When other lanes are active on the machine, serialize shared Git mutations:
   `fetch --prune`, worktree creation or removal, local branch deletion, and
   merges happen one at a time and never while a sibling lane runs them.
   Committing and publishing your own branch from your own worktree is not a
   shared mutation.

Never discard, overwrite, stash, or commit unrelated work merely to obtain a
clean tree, and never reuse a worktree for a different Issue. Beyond the
branch and the assignment the script creates, do not comment on or otherwise
mark the Issue unless documented maintainer policy requires it.

### 3. Bound the implementation

1. Run `assess-change-impact` against the Issue and affected paths.
2. Translate the Issue acceptance criteria into code, test, documentation,
   migration, configuration, and security obligations.
3. Implement one coherent outcome. Avoid opportunistic cleanup. For a fix,
   name the line where the fault shows before editing; a fix that cannot name
   it rests on an unverified premise, so reproduce first. Before restoring a
   path that was removed, read why it was removed (`git log -p -S <symbol>`).
4. If the Issue cannot produce one reviewable Pull Request, stop and recommend
   a split. Do not create follow-up Issues without authorization.
5. If the fix must also reach a maintenance line, note that in the bound
   outcome. The `main` pull request is still this lane; the backport is the
   follow-up in step 6 after it lands.

### 4. Verify and review

1. Add focused deterministic tests while implementing. Every new or changed
   test passes the `test-audit` authoring gate first: one owner per contract
   at its strongest boundary, a named regression, and no test-only seam. A
   fix carries one or two tests that fail before it and pass after. Read
   `${AGENT_KIT_HOME:-$HOME/.agents/agent-kit}/skills/test-audit/SKILL.md`
   when the repository has no stub for it.
2. Run `simplify-change` on the complete diff against the merge base: cut it
   to the smallest complete fix and drop tests without a named failure. Read
   `${AGENT_KIT_HOME:-$HOME/.agents/agent-kit}/skills/simplify-change/SKILL.md`
   when the repository has no stub for it. Keep its report for the Pull
   Request. After later review repairs, simplify only the new changes.
3. Run `verify-change` and retain exact commands, results, skips, and remaining
   uncertainty. At minimum for ship: the local gates listed in `AGENTS.md`
   (and the matching jobs in `.github/workflows/ci.yml`). Do not assume Cargo.
   Results from a dirty worktree are provisional: step 5 verifies the
   committed and the published candidate again.
4. Run **`autoreview` before committing** (or before push if already committed).
   Do **not** vendor the skill into this repo. Resolve the shared helper (env
   `AUTOREVIEW`, else agent-skills / `AGENTS_HOME` / shared install path—see
   `AGENTS.md` “Agent delivery closeout”). Do not skip because CI is green:

   ```bash
   # After commit on a topic branch (preferred):
   "$AUTOREVIEW" --mode branch --base origin/main
   # Uncommitted work only:
   "$AUTOREVIEW" --mode local
   ```

   Read the shared autoreview `SKILL.md` next to the helper for engines,
   findings policy, and when to stop. Fix actionable findings; rerun tests and
   autoreview until the helper exits 0 with no accepted/actionable findings, or
   document a maintainer-judgment blocker in the PR body.
5. When the Issue has acceptance criteria a user or operator can observe (a
   UI flow, CLI output, an API response, a generated file, state that survives
   a restart), run `validate-behavior` in a fresh subagent that has not seen
   the implementation. Give it only the acceptance criteria as the contract
   and access to the running target; read
   `${AGENT_KIT_HOME:-$HOME/.agents/agent-kit}/skills/validate-behavior/SKILL.md`
   when the repository has no stub. A `fail` blocks publishing: fix, then
   rerun the affected clauses. Skip it for refactors, docs, CI, and other
   changes with nothing observable.
6. Inspect the final diff for scope, generated artifacts, secrets, and
   accidental runtime state.
7. In the PR description (or implement-only handoff), report the
   simplify-change deltas, verify-change evidence, the autoreview
   command + clean/fixed/rejected outcome, **and** the validate-behavior
   clause results or why it was skipped.

### 5. Publish when authorized

1. Stage only the intended paths and create a narrow imperative commit. Never
   use `--no-gpg-sign`. If signing fails, stop and fix GPG. Immediately before
   publishing, run `git fetch --prune origin` and
   `git merge-base --is-ancestor origin/main HEAD`. If the check fails, refresh
   the branch onto `main` and rerun the affected checks. Otherwise refresh only
   for a failing gate, an explicit request, or a sibling lane that landed on a
   shared surface (listed as collision surfaces in `## Parallel delivery lanes` in `AGENTS.md`). Do not rebase merely because `main` advanced.
   Run `verify-change` again on the committed candidate, on a clean tree,
   before publishing.
2. Publish the claim branch from the lane worktree:

   ```sh
   LANE_TOKEN=<token> bash "${AGENT_KIT_HOME:-$HOME/.agents/agent-kit}/skills/deliver-ready-issue/scripts/issue-lane.sh" push <issue>
   ```

   It publishes GitHub-verified commits through the kit's
   `scripts/gh-verified-push.sh` (GraphQL `createCommitOnBranch`) and resets
   the worktree to the published commit, so local `HEAD` is the Pull Request
   head. It refuses (exit 3) a lane whose owner marker does not match
   `LANE_TOKEN`, unless the maintainer approved `--yes`. It refuses a dirty
   tree, a commit message that contains this machine's home directory,
   checkout path, or host name, a branch outside the lane, a branch that was
   never claimed, and a checkout that does not descend from the published
   branch. `push` refuses a rebased or merged branch, even one that keeps
   the published tree. Refresh after a publish by rebasing onto `main`, never
   by merging it, then publish with `push <issue> --rebased`: it publishes the
   rebased work as one verified commit on the scratch branch
   `lane-publish/<issue>/rebase` and moves the claim branch onto it with one
   ref update guarded by the old tip, only when this checkout once held that
   tip. If it stops, run it again; it never overwrites work another checkout
   published. A first `push` after rebasing onto a newer `main`, while the
   claim branch holds no lane commits yet, takes that path by itself, so the
   Pull Request never re-adds what `main` gained since the claim. Confirm it reports `verification.verified=true`. Publish
   with `git push` instead only when `AGENTS.md` (`### Verified commits on
   GitHub`) says the repository does, or the user asks. After `push` syncs
   the worktree, run `verify-change` once more on the published SHA (local
   `HEAD`); its results are the ones the Pull Request reports.
3. Open the Pull Request as a draft with the first published commit, then mark
   it ready once verification and review are complete and `mergeable` is no
   longer `UNKNOWN` (`gh pr ready <pr>`). The Pull Request:
   - closes the Issue with a visible `Closes #<issue>` line;
   - may list public lane fields only: claim branch, repo-relative worktree
     (for example `.worktrees/issue-N` — never an absolute path), base SHA,
     published SHA, authority ceiling. Never hostname, FQDN, home path,
     absolute worktree path, IP address, LAN or employer network name,
     environment state, digest, tenant name, release-hold language, or
     other environment inventory;
   - summarizes behavior rather than file operations;
   - lists verification evidence, autoreview closeout, and any skipped checks;
   - calls out configuration, compatibility, migration, and security impact;
   - includes an agent transcript when the project workflow requires it,
     with local paths already omitted.
4. Return the Pull Request URL. Do not publish when the ceiling is Implement.

### 6. Land when authorized

1. Land as soon as the Pull Request is ready, its head is the reviewed,
   verified commit, and its dependencies still permit landing. Do not wait for
   CI first; the required checks gate the merge:

   ```sh
   LANE_TOKEN=<token> bash "${AGENT_KIT_HOME:-$HOME/.agents/agent-kit}/skills/deliver-ready-issue/scripts/issue-lane.sh" land <issue> --pr <pr>
   ```

   Like `push`, it refuses (exit 3) a lane that is not yours unless the
   maintainer approved `--yes`. It also refuses a Pull Request title or body
   that contains this machine's home directory, checkout path, or host name;
   edit the text and land again. It refuses a Pull Request linked to close any
   Issue besides the lane's own; a plain mention is fine. It watches the checks until every required
   check passes (every check when the repository requires none), naming any
   optional check still running, then squash-merges with local `HEAD` as the merge
   precondition (pass `--head <sha>` for another reviewed commit), so GitHub
   refuses the merge if the head moved. It succeeds only once the default
   branch contains the merge and the Issue closed, and only then deletes the
   claim branch on GitHub. Run it in the background and keep working while the
   checks run. Exit 4: the head moved; review the new head and land again.
   Exit 5: a failed check, a conflict, or a branch behind `main`; fix it under
   the landing rules below, `push` (`push --rebased` after a rebase onto
   `main`), and land again. Exit 6: still not
   mergeable when the watch timed out; land again to keep watching. Exit 7:
   merged, but a postcondition is unconfirmed; land again to recheck. A
   timeout ends observation, not the task.
2. Resolve review feedback in the same branch, `push`, and land the new head.
3. Never queue GitHub auto-merge: a queued request survives later pushes and
   can land a head nobody reviewed. Do not use GitHub rebase-merge when
   Verified commits matter. Never retry a merge blindly: `land` reconciles an
   uncertain response from the Pull Request state and is safe to rerun.
4. The closed Issue ends the claim; the assignment stays as history. Remove
   the local lane, serialized with other shared Git mutations:

   ```sh
   git worktree remove .worktrees/issue-<issue>
   git branch -D <type>/<issue>
   git worktree prune
   ```

   Squash merges are invisible to `git branch --merged`; confirm the landing
   with `gh pr view <pr> --json state,mergeCommit` before deleting. Leave the
   primary checkout untouched unless the user asks to synchronize it. A lane
   that is abandoned before publishing releases its claim with
   `LANE_TOKEN=<token> bash "${AGENT_KIT_HOME:-$HOME/.agents/agent-kit}/skills/deliver-ready-issue/scripts/issue-lane.sh" release <issue>`,
   which removes the owner marker first, then the branch, and refuses another
   lane's claim, a branch with commits, or an open Pull Request unless told
   to (`--yes`). The lane ends here: choosing the next Issue belongs to
   whoever asks for it (step 1 of "Prove readiness") or to the lead of a
   parallel run, not to a closing step of this lane.
5. When the landed fix must also reach a maintenance line, follow
   [prepare-release maintenance lines](../prepare-release/references/maintenance-lines.md).
   After the `main` pull request lands, open one pull request per supported
   line, newest to oldest, from a worktree on that line, built with
   `git cherry-pick -x`. Name the source and destination commits, and any
   adaptation. A skipped line is explained on the source pull request. This
   follow-up is not a second lane: do not claim a new branch for the same
   Issue, and do not run `issue-lane.sh land` against a non-default base.

Landing rules:

- Never rerun CI to chase green. Classify each failed check against the
  newest `main` run of the same job: fix a failure the change caused; a
  failure that also fails on `main` is inherited, and a red `main` is an
  emergency fixed in its own change first. Name inherited failures in the
  Pull Request. `land` blocks on any failed check; pass
  `--accept-failed "<check>"` for each inherited failure of a check that is
  not required. A failed required check never lands. An optional check that
  fails after the merge is classified the same way on `main`; a repository
  that wants a slow check to gate merges marks it required.
- A failure that does not reproduce and is unrelated to the change is a flaky
  test: open an Issue with the failing output before any rerun, and fix the
  flake rather than rerunning it again.
- Refresh onto `main` only for a conflict, a failing gate, or an explicit
  request, never just because `main` moved.

Never bypass checks, relax protection, or merge beyond the authority ceiling.

## Report completion

Return to the maintainer in the session (not on GitHub):

- Issue and authority ceiling;
- claim state (claimed, unclaimed under Implement, or taken over), local
  worktree path if useful privately, branch, base SHA, final commit, and Pull
  Request when created;
- implemented outcome;
- simplify-change deltas, verification evidence (commands + results),
  autoreview closeout, and validate-behavior results or why it was skipped;
- merge state, any maintenance-line backport pull requests, and newly
  available follow-up work when applicable;
- blockers, skipped checks, and remaining uncertainty.

## Boundaries

- Deliver only the selected Issue; do not choose project priority.
- Do not implement blocked work or infer that silence grants ownership.
- Work only inside your lane worktree. Never switch, reset, stash, or clean the
  primary checkout or another lane's worktree, and never delete a worktree or
  branch you do not own.
- Never work around a lost claim race with a differently named branch, a
  forced ref update, or by removing another lane's assignment. Never release
  and claim again a lane that `takeover` can move.
- Keep secrets, credentials, logs, databases, and runtime state out of Git.
- Never put hostnames, FQDNs, IP addresses, home directories, absolute worktree
  paths, LAN or employer network names, deployment or environment state, image
  or artifact digests, tenant or customer names, release-hold or rollout-hold
  language, or other private environment inventory on public Issues, Pull
  Requests, comments, or commit messages.
- Do not substitute a successful build for Issue acceptance evidence.
- Do not close an Issue manually when the implementation has not landed.
