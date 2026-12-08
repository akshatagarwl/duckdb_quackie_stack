# Brief: `read_session_pending` in quackie_stack (branch feat/session-pending)

You are `quackie-task-session-pending`, a Sonnet task session for
`congress-of-floaters-product-lead` (the cof lead). The repo is held by `DuckDB-division-lead`, which
routes the PR review. Status: approved. Teague, 2026-12-07 in the cof lead's session, dialog:
"Step 1 + quackie_stack" (filed by the Secretary, chief-of-staff c3c230cbe). No brainstorming.
Ask Teague nothing; take a default, record it, continue. End with the `session-handoff` skill,
part 3.

## STAR

**Situation.** quackie_stack (`teaguesterling/duckdb_quackie_stack`) is a DuckDB extension that
reads AI session logs (Claude Code, pi, agy, opencode) as tables: `read_session_events`,
`read_session`, `read_session_list` and others. It was built for congress-of-floaters (cof), the
fleet's session manager. cof reads each session's open tool calls from its transcript in Python
(`cof` `_open_calls`) to show what a waiting session is about to run.

**Task.** Add the table function proposed in cof's design
`/srv/logical/workspace/home/teague/Projects/congress-of-floaters/main/docs/superpowers/specs/2026-12-07-hook-state-design.md`,
section "Proposed addition to quackie_stack" (read it all first):
`read_session_pending(path, runtime := 'auto', subagents := false)`, one row per tool call with
no result yet, columns `session_id`, `runtime`, `call_id`, `tool`, `input`, `ts`, `turn`, `seq`.
1. **Rule:** it must match cof's `_open_calls`
   (`/srv/logical/workspace/home/teague/Projects/congress-of-floaters/main/cof/`, find it with
   `rg`): a turn end after a call closes it, because a crashed call never gets a result.
2. **Test first**, `test/sql/pending.test`, synthetic logs for each runtime the extension reads:
   a finished call gives no row; a call with no result gives one row with its tool and input; a
   call with no result before a turn end gives no row. See it red before the code.
3. **Truncated last line**, the design's fourth case (a last line cut inside a UTF-8 character
   must not fail the query): do it only if it fits the budget after 1-2. If it needs a reader
   change, it is its own commit; if you stop, write the case down as not done.
4. Not in scope: `read_opencode_pending`, a "latest state" macro, any change in cof.

**Result now.** Worktree
`/srv/logical/workspace/home/teague/Projects/duckdb_quackie_stack/trees/session-pending`, branch
`feat/session-pending` from origin/main `f8a2607` (v0.1.0 is tagged there), submodules checked
out (duckdb v2.0.1), plus this brief. No build in this worktree yet.

## Limits

- **No new load-time community-extension dependency.** `pending.test` may `require` core
  extensions only (for example `json`); name every `require` in the report.
- Builds and tests go through Slurm only, with the sizes below. Never run a build or a test
  suite outside Slurm. Name every job.
- Never push, merge, tag or open a PR. Commit with `git commit -- <files>`. Do not touch
  `main/` of any repo, cof, or any service. Do not install anything. Do not run claude, agy, pi
  or opencode.
- Use only synthetic logs that you write. Do not read live transcripts under `~/.claude/projects/`
  or other runtimes' live logs.
- Secret fence: never open `~/.config/<service>/` files, `*.env`, token files,
  `~/.pi/agent/models.json`.
- **A park warning may come** (longbottom root-disk swap, from the chief of staff or the lead):
  commit what you have and update the report at once. Commit after each step anyway.
- **Advisor: at most one call.** No subagents. `TMPDIR=/srv/logical/workspace/home/teague/tmp`.
  Mark claims M (measured) or I (inferred).

## Steps and tools

| Step | Tool |
|---|---|
| Read files | Read |
| Search | Bash `rg` |
| Edit | Edit; Write for a new file |
| Build | Bash `srun` (below) |
| Tests | Bash `srun` (below) |
| Commit | Bash `git commit -- <files>` |

```
cd /sl/workspace/home/teague/Projects/duckdb_quackie_stack/trees/session-pending
ID=(-J quackie-pending-<what> --comment="session=$CLAUDE_CODE_SESSION_ID")
srun "${ID[@]}" -p batch -n 1 -c 8 --mem=16G --constraint=avx2 -t 120 make release       # build
srun "${ID[@]}" -p ci -n 1 -c 4 --mem=8G --constraint=avx2 -t 30 <test command>          # tests
```
Take the exact test command from the repo (Makefile, `docs/`, CI config). Run `pending.test`
alone first, then the whole `test/sql` suite once at the end.

## Token budget

Estimate (E) **7.5 M**; hard line (H) **15 M**, hook-state track. cfo-oncall measures your spend;
do not report a figure of your own.

## Report contract

Write `/srv/logical/workspace/home/teague/state/session-ends/2026-12-07-quackie-task-session-pending.md`
first (first line `PARTIAL`), update it after each commit, and send it to
`congress-of-floaters-product-lead`. First line `DONE` or `PARTIAL` when final. Then: commits (sha,
one line each); each test case and how you saw it fail; Slurm job ids with their results (test
counts); every `require` in the tests; where your rule differs from cof's `_open_calls`, if
anywhere; defaults you took; what is not done; every step where you left a named tool, and why.
Last line `END`.
