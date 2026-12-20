#!/usr/bin/env bash
# Check (or render) a consuming repository against the latest agent-kit (main).
#
# Usage: check-consumer.sh <kit-dir> <repo-root> [--render]
#
# Checks:
#   - every default skill (templates/default-skills.txt) has a stub in
#     .agents/skills/<name>/ that is exactly the rendered templates/stub-SKILL.md
#     (only SKILL.md, no vendored references or scripts);
#   - any other .agents/skills/<name> that matches a kit skill (opt-in skills)
#     is also a stub, never a vendored copy;
#   - vendored scripts (templates/vendored-scripts.txt) are byte-identical to the kit
#     (validate-workflow-skills.sh; gh-verified-push.sh is optional and not listed);
#   - AGENTS.md has the ## Agent skill profile section with its contract
#     headings (templates/agent-skill-profile.md; a heading whose first line
#     starts with "Optional:" is not required); .agents/project.md is gone;
#   - .claude/skills, when present, is a symlink to ../.agents/skills, because
#     Claude Code discovers skills only under .claude/skills;
#   - AGENTS.md references Sannrox/agent-kit and keeps the parallel-lane policy;
#     CLAUDE.md is a symlink to AGENTS.md (a regular file that names AGENTS.md
#     is still accepted); .gitignore ignores /.worktrees/.
# --render rewrites the default stubs, existing opt-in stubs and vendored scripts,
# and creates the .claude/skills link when nothing is at that path.
set -euo pipefail

kit="${1:?kit dir}"; root="${2:?repo root}"; mode="${3:-check}"
errors=0
fail() { printf 'agent-kit check: %s\n' "$1" >&2; errors=$((errors + 1)); }

skills="$(tr '\n' ' ' < "${kit}/templates/default-skills.txt")"
if [ -d "${root}/.agents/skills" ]; then
  for d in "${root}"/.agents/skills/*/; do
    [ -d "$d" ] || continue
    n="$(basename "$d")"
    case " $skills " in *" $n "*) continue ;; esac
    [ ! -f "${kit}/skills/${n}/SKILL.md" ] || skills="${skills} ${n}"
  done
fi
scripts="$(tr '\n' ' ' < "${kit}/templates/vendored-scripts.txt")"

render() { # render <skill>
  local name="$1" canon="${kit}/skills/$1/SKILL.md" desc title
  desc="$(sed -n '2,/^---$/s/^description: //p' "$canon" | head -n 1)"
  title="$(sed -n 's/^# //p' "$canon" | head -n 1)"
  awk -v n="$name" -v d="$desc" -v t="$title" '{
    gsub(/\{\{name\}\}/, n); gsub(/\{\{title\}\}/, t);
    i = index($0, "{{description}}")
    if (i) $0 = substr($0, 1, i - 1) d substr($0, i + 15)
    print }' "${kit}/templates/stub-SKILL.md"
}

for s in $skills; do
  if [ ! -f "${kit}/skills/${s}/SKILL.md" ]; then
    fail "skill ${s} does not exist in agent-kit main"; continue
  fi
  dir="${root}/.agents/skills/${s}"
  if [ "$mode" = "--render" ]; then
    rm -rf "$dir"; mkdir -p "$dir"; render "$s" > "${dir}/SKILL.md"
  fi
  [ -f "${dir}/SKILL.md" ] || { fail "missing stub .agents/skills/${s}/SKILL.md"; continue; }
  extra="$(cd "$dir" && find . -mindepth 1 ! -name SKILL.md | head -n 1)"
  [ -z "$extra" ] || fail ".agents/skills/${s} must contain only the SKILL.md stub (found ${extra#./})"
  render "$s" | cmp -s - "${dir}/SKILL.md" || fail ".agents/skills/${s}/SKILL.md differs from the rendered stub (run --render)"
done


for f in $scripts; do
  [ -f "${kit}/scripts/${f}" ] || { fail "script ${f} does not exist in agent-kit main"; continue; }
  # Replace, never rewrite in place: the vendored wrapper may be the script
  # bash is running, and bash reads it as it goes (#91). The temp file copies
  # the existing file first so it keeps the mode the consumer tracks; a new
  # one is created without the executable bit (scripts run through their
  # interpreter).
  if [ "$mode" = "--render" ]; then
    dest="${root}/scripts/${f}"; next="${dest}.render.$$"
    if [ -e "$dest" ]; then cp "$dest" "$next"; else : > "$next"; fi
    cat "${kit}/scripts/${f}" > "$next" && mv -f "$next" "$dest"
  fi
  cmp -s "${kit}/scripts/${f}" "${root}/scripts/${f}" || fail "scripts/${f} differs from agent-kit main (run --render)"
done

link="${root}/.claude/skills"
if [ "$mode" = "--render" ] && [ ! -e "$link" ] && [ ! -L "$link" ]; then
  mkdir -p "${root}/.claude"; ln -s ../.agents/skills "$link"
fi
{ [ ! -e "$link" ] && [ ! -L "$link" ]; } || [ "$(readlink "$link")" = "../.agents/skills" ] \
  || fail ".claude/skills must be a symlink to ../.agents/skills so Claude Code finds the stubs"

[ ! -e "${root}/.agents/project.md" ] || fail ".agents/project.md is retired; fold its unique content into ## Agent skill profile in AGENTS.md"
grep -Fqx "## Agent skill profile" "${root}/AGENTS.md" 2>/dev/null || fail "AGENTS.md is missing ## Agent skill profile (see templates/agent-skill-profile.md)"
grep -q '^Feature: .' "${root}/AGENTS.md" 2>/dev/null || fail "AGENTS.md ## Agent skill profile is missing the Feature: line"
while IFS= read -r h; do
  grep -Fqx "$h" "${root}/AGENTS.md" 2>/dev/null || fail "AGENTS.md is missing heading: $h"
done < <(awk '/^### /{h=$0; next} h!="" && NF {if ($0 !~ /^Optional:/) print h; h=""} END{if (h!="") print h}' "${kit}/templates/agent-skill-profile.md")

grep -Fq "Sannrox/agent-kit" "${root}/AGENTS.md" 2>/dev/null || fail "AGENTS.md does not reference Sannrox/agent-kit"
grep -Fqx "## Parallel delivery lanes" "${root}/AGENTS.md" 2>/dev/null || fail "AGENTS.md is missing ## Parallel delivery lanes"
grep -Eq 'issue-lane\.sh"?[[:space:]]+claim' "${root}/AGENTS.md" 2>/dev/null || fail "AGENTS.md does not name issue-lane.sh claim"
# CLAUDE.md is a symlink to AGENTS.md, so Claude Code loads the policy itself.
# A regular file that names AGENTS.md is still accepted.
if [ -L "${root}/CLAUDE.md" ]; then
  [ "$(readlink "${root}/CLAUDE.md")" = "AGENTS.md" ] || fail "CLAUDE.md must be a symlink to AGENTS.md"
else
  grep -Fq "AGENTS.md" "${root}/CLAUDE.md" 2>/dev/null || fail "CLAUDE.md does not point to AGENTS.md (make it a symlink to AGENTS.md)"
fi
grep -Fq "/.worktrees/" "${root}/.gitignore" 2>/dev/null || fail ".gitignore does not ignore /.worktrees/"

if [ "$errors" -gt 0 ]; then
  printf 'agent-kit check failed: %d problem(s) against agent-kit main\n' "$errors" >&2
  exit 1
fi
printf 'agent-kit check passed (agent-kit main, %d stubs)\n' "$(wc -w <<<"$skills")"
