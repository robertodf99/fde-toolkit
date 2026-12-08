---
name: side-task
description: Use when, during a working session, the user asks for something that is not the task in progress (related or not), before starting it.
---

# Side task

Keep the current task moving. Decide in order, before starting the new request:

a) Roles never spin off. If the first message assigned an agent-workflow role or the
terminal is labelled `role=*`, put the request in the role report or record it as
out of scope. Unattended/non-interactive runs (`claude -p`, `codex exec`) do the same.
b) Only an explicit request to do it "here"/"in this session" (e.g. "do it here") overrides: answer here.
A "here" inside a question does not override. An explicit "in a new session" request means spin off.
c) If it advances, corrects, clarifies or verifies the current task or its PR, answer here.
d) A quick answer needs no work: one reply from what is known or one quick read,
with no edits or investigation. Answer here.
e) Anything else needing its own work (edits, investigation, a deliverable) spins off,
related or unrelated; unrelated requests just carry less context.

With no task in progress yet, just do the request, still respecting rule a).

- "Rename this var in the diff" → here.
- "What does flag X do?" → here, if known or answered by one quick read.
- "While you're at it, why does CI fail on main?" → spin off.
- "Draft the release notes for the other package" → spin off.
- "Investigate that other bug here" → here.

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
Ignore that section's blocker/ask text: missing or ambiguous spaces use the fallback below.
If `herdr-app ls` fails or the space is missing/ambiguous, use the fallback below.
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
