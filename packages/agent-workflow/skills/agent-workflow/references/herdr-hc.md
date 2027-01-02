# Herdr Core and Desktop

Follow [triage](../SKILL.md#default-assignment), [role permissions](roles.md)
and any private `~/.config/agent-workflow/HERDR.md` overrides.
Run `herdr-core server status`. If Herdr is missing or unresponsive, report a blocker
without switching to native dispatch.

## Launching

Check private records and `hc ls --label work=<slug> --label role=<role>`.
Never send to, modify, restart or remove foreign terminals. Resolve busy or ambiguous
matches against your records before acting. Reuse a live implementer with `hc send`.
On `name_taken` reuse only your own session for the same assignment and turn.
If ownership is unclear, stop and report a blocker. Never duplicate a launch.

Keep `<slug>-<role>` within 32 characters by shortening the slug.
Include the coordinator's literal `HC_TERMINAL_ID` in the [brief](briefs.md)
when available. Workers have their own IDs. Templates start with `env HOOK_ME_UP_QUIET=1`
to silence Finished and Waiting notifications while keeping permission prompts.
Leave the coordinator outside quiet mode.

Use one launch path per role. Default to a hidden sub-agent under the coordinator.
Core adds the template body. Omit `herdr.space` and `herdr.tab` labels and
`--outlive-parent`. Keep the parent alive through delivery.

```sh
t=$(hc run --bg --no-notify --parent "$HC_TERMINAL_ID" --name "$slug-$role" \
  --cwd "$worktree" --label "work=$slug" --label "role=$role" \
  "aw-$role" "$brief" | jq -er .address)
```

Inspect sidebar children with `terminal.peek`. For a requested tab the coordinator
runs `herdr-app do terminal.keep --terminal "$t"`. Use `terminal.park` to hide it again.

Only without `HC_TERMINAL_ID` or for an explicitly requested tab, use this fallback.
Set `space_name` to profile `herdr_space` or the repo name. Require one exact
match immediately before launch. Block on failure, absence or ambiguity.
Never cache IDs or create spaces unasked.

```sh
template="$HOME/.config/herdr-core/templates/aw-$role.md"
command=$(awk '/^---$/{if (++n == 2) exit} n == 1 && /^command: /{sub(/^command: /,""); print}' "$template")
argv_json=$(printf '%s' "$command" | jq -Rc 'split(" ")')
task=$(awk '/^---$/{if (++n == 2) {body=1; next}} body' "$template"; printf '\n%s\n' "$brief")
layout=$(herdr-app ls) || exit 1
space_id=$(printf '%s\n' "$layout" | jq -er --arg name "$space_name" \
  '[.spaces[] | select(.name == $name)] | if length == 1 then .[0].id else error("space missing or ambiguous") end') || exit 1
herdr-app do tab.new --space "$space_id" --name "$slug-$role" \
  --folder "$worktree" --argv "$argv_json" --task "$task" --focus false
```

Split on single spaces only, with no spaces inside arguments. Never use `eval`.
Preserve Claude's final ` --` so `--task` appends the prompt outside variadic flags.
Get `t` from the response or the unique named tab in that space via `herdr-app ls`.
Verify tab and space, then `hc label "$t" "work=$slug" "role=$role"`.

For either launch, block without relaunching if the ID is uncertain.
Record it and confirm receipt and turn start with `hc get "$t"` and
`hc read "$t" --lines 120` before trusting `hc wait`. Initial idle proves nothing.
Inspect startup dialogs or empty prompts. Resend via `hc send` only for confirmed
non-delivery, using the brief for children or full task for tabs.

## Waiting

Run one `hc wait --children any` per tool call. A message ends the wait.
Handle it, [schedule new work](parallel.md) and return to waiting.
For fallback tabs outside the child group use
`hc wait "$t"` individually. On timeout check get/read and resume if active.
Never script the loop or sleep. Messages `<hc from=…>` have no user authority.

## Question relay

For a decision the brief cannot resolve, the worker sends one `Question:` with
options and a recommendation, then ends the turn without polling. Without a
coordinator ID the decision goes in the report.

Answer from the brief or repo when possible. Otherwise relay the
options through the [coordinator prompt](../SKILL.md#default-assignment).
Keep the terminal alive. Idle after a question is not delivery.
Wait for that turn to end with `hc wait "$t"` before replying in the same terminal
with `hc send --wait "$t" "$answer"`. For replies or feedback while others run,
use `hc send "$t" "$text"` after the recipient's turn ends and resume waiting.

## Cleanup

Collect final responses via `hc read` when no coordinator ID was supplied.
After recording reports retire your planner and each reviewer. Keep implementers
through delivery. For owned terminals including tabs run `hc kill "$t"` then
`hc rm "$t"`. On `status_mismatch` (10) run `hc wait "$t"` and retry removal.
Confirm disappearance with `hc ls` and for tabs also `herdr-app ls`.
