<!-- Canonical source: Sannrox/agent-kit skills/deliver-ready-issue. Derived from Sannrox/shikigami@331897846885e4a55697b0f1006d03b4f2a7495e. Repository-specific facts live in the consuming repository's AGENTS.md (## Agent skill profile and the sections it builds on). -->

# Parallel delivery lanes

Use this reference when one lead runs several `deliver-ready-issue` lanes at
once, for example three ready Issues delivered by three agents on one or
several machines. `AGENTS.md` ("Parallel delivery lanes") owns the
policy: lane definition, GitHub claims, the three-lane limit, collision
surfaces, isolation, and serialization. This reference owns the lead procedure.

Every lane still runs `deliver-ready-issue` unchanged: one Issue, one claim
branch `<type>/<issue>`, one worktree or dedicated clone, one Pull Request, one
owner. The lead stays hands-on. It claims the lanes on GitHub, verifies
consequential conclusions, lands lanes one at a time, and may take over a
stalled lane. It is not an orchestration-only role.

## 1. Select lanes

1. Run `advance-issue-frontier` in report-only mode. Candidate lanes are the
   ready, mutually independent Issues it reports, in its presentation order,
   unless the user named the Issues explicitly.
2. Count live lanes on GitHub before adding any. Claims are what GitHub shows,
   not what this machine has checked out:

   ```sh
   bash "${AGENT_KIT_HOME:-$HOME/.agents/agent-kit}/skills/deliver-ready-issue/scripts/issue-lane.sh" capacity
   bash "${AGENT_KIT_HOME:-$HOME/.agents/agent-kit}/skills/deliver-ready-issue/scripts/issue-lane.sh" check <issue>
   ```

   New lanes fit within the remaining capacity of the three-lane limit, which
   `capacity` counts: draft implementation Pull Requests plus claim branches
   without one. Ready Pull Requests (landing), expired claims, and stale claim
   branches are
   reported but not counted. Do not
   count assigned or planned work as a running lane, and do not start a lane
   for an Issue whose check says `claimed`, even when your own login claimed
   it: only the matching `LANE_TOKEN` makes a lane yours (`mine`).
3. Reject candidate pairs that touch the same collision surface listed as collision surfaces in `## Parallel delivery lanes` in `AGENTS.md`. Run such Issues in sequence.
4. Resolve one authority ceiling for the run. Claiming needs Publish or Land,
   or an explicit claim authorization; without it the lanes are invisible to
   other machines and must be reported as such. Land authority still lands one
   lane at a time.

Stop and report when capacity, collisions, or authority are unclear. Selecting
fewer lanes is always acceptable; selecting colliding lanes is not.

## 2. Claim and open each lane

The lead claims every lane on GitHub before any worker starts, so that workers
on other machines and other leads see the lanes immediately:

```sh
LANE_AGENT=<agent> bash "${AGENT_KIT_HOME:-$HOME/.agents/agent-kit}/skills/deliver-ready-issue/scripts/issue-lane.sh" claim <issue>
```

The script prints the branch `<type>/<issue>`, the base SHA, the assignee, and
the lane token. Record branch and base in the ledger; hand the token only to
that lane's worker, which passes it as `LANE_TOKEN` to `check`, `release`,
`push`, and `land`. Never write the token into the ledger on GitHub. Exit code 3 means another lane claimed the Issue
between the frontier run and now, or the lane limit is reached (the script
prints which): drop the candidate, do not rename the branch, and refill the
slot from the frontier order only if `capacity` shows a free lane.

Prepare isolation per machine. On a machine with an existing checkout the lead
adds the worktree, serialized with other shared Git mutations:

```sh
git fetch --prune origin
git worktree add --track -b <type>/<issue> .worktrees/issue-<issue> origin/<type>/<issue>
test "$(git -C .worktrees/issue-<issue> rev-parse HEAD)" = "<base>"
```

On a machine without a checkout, such as a cloud agent, the worker clones the
repository and checks out `<type>/<issue>`; that clone is its lane worktree
and must show the same base SHA before work starts.

Give every worker a lane brief with real values. Pasting an Issue number is
context, not the brief.

```text
Lane brief
- repository: <owner/name>
- Issue: <url> — <title>
- authority ceiling: <Implement | Publish | Land>
- claim branch: <type>/<issue> (already exists on GitHub; you are assigned)
- base SHA: <base>
- lane worktree: .worktrees/issue-<issue> (repo-relative; never an absolute
  path or hostname), or a fresh clone of the repository on the claim branch
- reserved by sibling lanes, do not touch: <surfaces or paths, or none>
- procedure: run deliver-ready-issue from "3. Bound the implementation"
  onward inside the worktree; readiness, claim, and isolation are done.
- publish only to the claim branch, with the path in AGENTS.md
  (gh-verified-push.sh when named and present, otherwise git push); open the
  Pull Request as a draft with "Closes #<issue>" and public lane fields
  (branch, repo-relative worktree, base SHA, published SHA, authority). Do
  not paste this internal brief, hostnames, or absolute paths onto GitHub.
  Mark the PR ready when verified.
- on a shared machine, fetch --prune, worktree add/remove, branch delete, and
  merge are lead-only; commit and publish only your own branch from your own
  worktree. Never enter the primary checkout or another lane's worktree.
- time bound: <minutes>. Run long commands with a timeout, so a hang ends
  as a failure you report. A lane silent past the bound is taken over.
- stop and report instead of continuing when: a dependency turns out to be
  open, the Issue needs a split, you need a reserved surface, verification
  needs a service that is unavailable, or the ceiling would be exceeded.
- report: the deliver-ready-issue "Report completion" contract, plus the
  final HEAD SHA and the exact verification commands you ran.
```

## 3. Run and monitor

1. Verify each worker started on the claim branch at the recorded base before
   accepting any later report.
2. Read worker reports as evidence, not as completion. Inspect the diff and the
   verification output of every lane before publishing or landing it.
3. Watch every open lane until it lands, is blocked, or is handed over. A
   lane that hangs sends no report, so never wait for one alone: check each
   lane at least every ten minutes and record the time and what changed in
   the ledger.

   ```sh
   LANE_TOKEN=<token> bash "${AGENT_KIT_HOME:-$HOME/.agents/agent-kit}/skills/deliver-ready-issue/scripts/issue-lane.sh" check <issue>
   ```

   With the lane's token, `check` also renews its lease, so a lane you watch
   never expires. Do not end your turn while a lane you started is open, unless the
   maintainer must answer. When you wait on a notification, also schedule a
   check that fires without one.
4. A lane is stalled when `check` reports no file change in its worktree for
   the stall threshold (30 minutes, `ISSUE_LANE_STALL_MINUTES`) and its Pull
   Request has no checks still running. A lane waiting on checks is not
   stalled. Take a stalled lane over in place:

   ```sh
   LANE_TOKEN=<token> LANE_AGENT=<agent> bash "${AGENT_KIT_HOME:-$HOME/.agents/agent-kit}/skills/deliver-ready-issue/scripts/issue-lane.sh" takeover <issue>
   ```

   The lead holds the token of every lane it claimed, so this needs no
   approval. It keeps the branch, Pull Request, and commits, fences the worker
   (its `push` and `land` are refused from then on), and prints a new token.
   Continue in the same worktree on the same claim branch, uncommitted work
   included, or hand the lane and the new token to a new worker. Never
   release and claim again, and never open a second lane for the same Issue.
   A lane the lead did not claim is taken over without the maintainer only
   when `check` reports it stalled on this machine or its lease expired; any other lane needs the
   maintainer (`takeover <issue> --yes`).
5. A blocked lane is reported and its claim kept until the maintainer decides.
   Never repurpose its branch or worktree for another Issue. A lane abandoned
   before any commit is released with
   `LANE_TOKEN=<token> bash "${AGENT_KIT_HOME:-$HOME/.agents/agent-kit}/skills/deliver-ready-issue/scripts/issue-lane.sh" release <issue>`.
6. Lanes on one machine run their test suites at the same time. A test that
   passes only as the sole process on the machine is broken. Every lane:
   - binds test listeners to port `:0` and reads the assigned port back,
     never a fixed port;
   - names temp paths with the process id and a unique suffix, never a fixed
     file name;
   - builds into its own artifact directory inside its worktree, never a
     cache or output directory shared with another lane;
   - treats a "one thread" test flag as serializing inside one process only;
     it does not isolate two lanes;
   - treats a test at 0% CPU as stuck, not slow (a deadlock, a build-lock
     wait, or a nested store checkout): find the cause instead of raising
     the timeout.

## 4. Publish and land in sequence

1. Each lane publishes to its claim branch from its own worktree with
   `issue-lane.sh push <issue>` under Publish authority, after
   `git fetch --prune origin` and `git merge-base --is-ancestor origin/main HEAD`
   pass. Publishing may happen concurrently.
2. Under Land authority each lane runs `issue-lane.sh land <issue> --pr <pr>`
   from its worktree as soon as its Pull Request is ready. Lanes may watch
   concurrently; each merges its own reviewed head once its checks pass, and a
   lane that conflicts with a sibling's landing reports exit 5 instead of
   merging.
3. After each landing, run `git fetch --prune origin` and recompute the
   frontier with
   `bash "${AGENT_KIT_HOME:-$HOME/.agents/agent-kit}/skills/advance-issue-frontier/scripts/frontier.sh"`.
   While the run's scope allows more Issues, refill the freed lane from it
   through "1. Select lanes"; record the refill in the ledger. Ask the
   remaining lanes to check `mergeable` and their tests against the new
   `main`. Refresh a lane onto `main` only for a conflict, a
   failing gate, an explicit request, or a sibling landing on a shared surface.
4. Remove the landed lane's local state, serialized with the other shared
   mutations on that machine:

   ```sh
   git worktree remove .worktrees/issue-<issue>
   git branch -D <type>/<issue>
   git worktree prune
   ```

   Because `main` is squash-merged, `git branch --merged` cannot detect a
   landed lane; confirm with `gh pr view <pr> --json state,mergeCommit` first.
   The merge already deleted the claim branch on GitHub.

## 5. Report

Keep one ledger for the run and return it with the final report:

| Issue | Branch | Base SHA | Owner | State | PR | Evidence | Blockers | Cleanup |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |

States are `claimed`, `implementing`, `verified`, `published`, `landed`,
`blocked`, `released`, and `handed over`. Report verified outcomes with links,
not launched work. Name every lane that is still open, who owns it, and what
unblocks it. Keep hostnames and absolute checkout paths in the session with
the maintainer, never on GitHub.

## Boundaries

- Never split one Issue across lanes or run two lanes for one Issue.
- Never claim with a differently named branch after losing the race, and never
  remove another lane's assignment or branch to make room.
- Never switch, reset, stash, or clean the primary checkout or another lane's
  worktree.
- Never exceed the three-lane limit (`issue-lane.sh capacity`) or the run's
  authority ceiling.
- Never land two lanes concurrently or land a lane whose sibling changed a
  shared surface without re-verifying it.
- Never delete a worktree or branch you do not own without the maintainer's
  confirmation.
- Never put hostnames, FQDNs, IP addresses, home directories, absolute worktree
  paths, LAN or employer network names, deployment or environment state, image
  or artifact digests, tenant or customer names, release-hold or rollout-hold
  language, or other private environment inventory on public Issues, Pull
  Requests, comments, or commit messages.
