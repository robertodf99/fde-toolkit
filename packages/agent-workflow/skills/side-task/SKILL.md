---
name: side-task
description: Spin the given request off into a new Herdr tab with a compact handoff of this session's context, keeping this session on its task.
disable-model-invocation: true
---

# Side task

User-only command: `/side-task <request>` (Claude Code) or `$side-task <request>` (Codex).
The arguments are the request. With no arguments, use the user's most recent request
that is not the current task. When invoked, always spin off, without judgement or confirmation.

Roles never spin off. If this session is an agent-workflow role worker, record the request in the role report.

## Private handoff

Write `~/.local/share/agent-workflow/handoffs/<UTCstamp>-<slug>.md`, never in the repo.
Use a UTC timestamp (`date -u +%Y%m%dT%H%M%SZ`) and a short, unique ASCII slug.
The expanded handoff path must contain no spaces. Before writing, create its directory
with `umask 077; mkdir -p "$(dirname "$handoff")"`; then write and `chmod 600 "$handoff"`.
At most ~40 lines; no secrets or `.env` content. Include only relevant context in this format:

```text
# Side task: <one line>
Origin: <runtime> session <HC_TERMINAL_ID or "outside Herdr">, busy with: <current task>
Repo: <absolute worktree>, base <branch>, current branch <branch>
Request: <user's words verbatim>; done when: <one line>
Decisions: <at most five bullets>
Files: <paths>
State: <SHA/PR/what was tried>
Constraints: <project language and repo rules>. Approvals of the origin task do NOT carry over.
Do not write in the origin worktree. If edits are needed, follow agent-workflow and create your own worktree/branch from the base.
```

## Spin off in Herdr

Set `space_name` to `herdr_space` from the profile or the repo name. Resolve it by
exact name immediately before launch using only the lookup snippet in
[herdr-hc.md](../agent-workflow/references/herdr-hc.md#before-launching).
Ignore that section's blocker/ask text: for a failed `herdr-app ls` or missing or ambiguous spaces use the fallback below.
Use the current agent's runtime, plain interactive: Claude → `command='claude --'`;
Codex → `command='codex'`. No `HOOK_ME_UP_QUIET` or role template.

```sh
argv_json=$(printf '%s' "$command" | jq -Rc 'split(" ")')
task="Read the handoff at $handoff and resolve the side task it describes. The user will talk to you in this tab."
herdr-app do tab.new --space "$space_id" --name "side-$slug" \
  --folder "$worktree" --argv "$argv_json" --task "$task" --focus false
```

Keep `side-<slug>` at most 32 characters. Get terminal ID `t` from the response or
the unique `side-<slug>` tab in that space in `herdr-app ls`; never relaunch on doubt.
Use `hc read "$t" --lines 60` to confirm the prompt arrived; resend with `hc send`
only if confirmed missing. If receipt cannot be verified, do not relaunch; tell the user
the tab name and that receipt is unverified. Do not label work/role, wait for it, kill
or remove it: it belongs to the user. Tell the user in one line: tab name, space, handoff path.
Continue the current task; do not compact the session.

## Without Herdr

This is not a blocker. Write the same handoff and tell the user to run, from the
repo in a new terminal, `claude "Read the handoff at <path> and resolve the side task it describes."`
(or `codex "Read the handoff at <path> and resolve the side task it describes."`).
Continue the current task. Ask nothing.
