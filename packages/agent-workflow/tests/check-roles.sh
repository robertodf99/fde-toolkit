#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
python3 - "$root" <<'PY'
from pathlib import Path
import re
import shlex
import sys

root = Path(sys.argv[1])
roles = ("planner", "implementer-simple", "implementer", "implementer-sensitive", "reviewer")
question_relay = '''When a decision cannot be made from the brief (not a routine doubt), and a
coordinator ID is provided, send one message:
`hc send <coordinator-id> "Question: <decision> Options: 1) … 2) … Recommended: …"`
Then end your turn; never wait or poll for the reply. The answer arrives later
in this same session; continue from there. Without a coordinator ID, put the
decision in your final report.'''
failures = []
def check(ok, message):
    print(("PASS " if ok else "FAIL ") + message)
    if not ok:
        failures.append(message)
    return ok
def markdown(path):
    return path.read_text().split("---", 2)[2].strip()
for folder, suffix, names in (
        ("agents", ".md", set(roles)),
        ("codex/agents", ".toml", {role.replace("-", "_") for role in roles}),
        ("hc/templates", ".md", {f"aw-{role}" for role in roles})):
    check({p.stem for p in (root / folder).glob(f"*{suffix}")} == names,
          f"{folder}: exactly the five expected roles")
for role in roles:
    try:
        native = markdown(root / f"agents/{role}.md")
        hc_path = root / f"hc/templates/aw-{role}.md"
        hc = markdown(hc_path)
        toml = (root / f"codex/agents/{role.replace('-', '_')}.toml").read_text()
        body = re.search(r'developer_instructions = """\n(.*?)\n"""', toml, re.S)
        check(hc.count(question_relay) == 1, f"{role}: decision relay ends the turn and resumes in the same session")
        shared_hc = hc.replace(question_relay + "\n\n", "", 1)
        check(body is not None and native == shared_hc == body[1].strip(),
              f"{role}: shared body parity across three runtimes, apart from the Herdr decision relay")
        command = hc_path.read_text().split("command: ", 1)[1].splitlines()[0]
        tab_argv = command.split(" ")
        check(tab_argv[:2] == ["env", "HOOK_ME_UP_QUIET=1"], f"{role}: quiet Herdr worker")
        check(all(tab_argv) and len(tab_argv) == len(shlex.split(command)),
              f"{role}: single-space argv split without quoted arguments")
        if role.startswith("implementer"):
            check("sole code writer in this worktree" in " ".join(native.split()),
                  f"{role}: one writer per worktree")
            check("--sandbox danger-full-access" in command and "--no-daemon" in command
                  and '-c approval_policy="never"' in command,
                  f"{role}: git permissions, no daemon or invisible approvals")
        if role in ("planner", "reviewer"):
            argv = shlex.split(command)
            check(command.endswith(" --"), f"{role}: final separator protects the tab.new prompt")
            flags = {flag: argv[argv.index(flag) + 1] for flag in
                     ("--model", "--effort", "--permission-mode", "--allowedTools", "--disallowedTools") if flag in argv}
            check(flags.get("--model") == "claude-opus-5-6" and flags.get("--effort") == {"planner": "high", "reviewer": "xhigh"}[role] and flags.get("--permission-mode") == "dontAsk",
                  f"{role}: Claude Opus 5.6 with role effort, without plan mode or permission questions")
            check(set(flags.get("--allowedTools", "").split(",")) == {"Bash", "Read", "Grep", "Glob", "WebFetch", "WebSearch"}
                  and set(flags.get("--disallowedTools", "").split(",")) == {"Edit", "Write", "NotebookEdit", "Agent", "Skill", "AskUserQuestion", "ExitPlanMode", "Workflow", "Artifact", "SendMessage"},
                  f"{role}: read tools and write/dispatch limits")
    except (OSError, IndexError) as error:
        check(False, f"{role}: {error}")
patterns = [("personal path", re.compile(r"/" + r"Users/")),
            ("email", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
            ("ticket", re.compile(r"\b[A-Z]{2,5}-[0-9]+\b"))]
private = Path.home() / ".config/agent-workflow/private-terms.txt"
terms = []
if private.is_file():
    terms = [line.strip() for line in private.read_text().splitlines()
             if line.strip() and not line.lstrip().startswith("#")]
repo = root.parent.parent
instructions = [repo / "AGENTS.md", repo / "CLAUDE.md", repo / "INSTALL.md", repo / "scripts/check-setup.sh"]
for path in instructions:
    check(path.is_file(), f"{path.relative_to(repo)} present")
for path in sorted(list(root.rglob("*")) + instructions):
    if not path.is_file():
        continue
    content = path.read_text()
    for label, pattern in patterns:
        # The checker defines the patterns; it contains no private examples.
        if pattern.search(content):
            check(False, f"privacy ({label}): {path.relative_to(repo)}")
    if any(term.casefold() in content.casefold() for term in terms):
        check(False, f"privacy (private term, value hidden): {path.relative_to(repo)}")
check(not failures, "generic privacy and local private terms")
precedence = [re.search(r"^\s*line\s*=\s*'([^']+)'$", path.read_text(), re.M)
              for path in (repo / "INSTALL.md", repo / "scripts/check-setup.sh")]
check(all(precedence) and precedence[0][1] == precedence[1][1], "same precedence line in guide and checker")
skill = root / "skills/agent-workflow/SKILL.md"
if check(skill.is_file(), "SKILL.md present"):
    check(len(skill.read_text().splitlines()) <= 120, "SKILL.md at most 120 lines")
    check(bool(re.search(r"^description: Use when", skill.read_text(), re.M)), "discoverable description")
    check("[question relay](references/herdr-hc.md#question-relay)" in skill.read_text(),
          "SKILL.md points to the coordinator question relay")
    check("[side-task](../side-task/SKILL.md)" in skill.read_text()
          and "roles never spin off." in skill.read_text(),
          "SKILL.md points to side-task and excludes roles")
side_task = root / "skills/side-task/SKILL.md"
if check(side_task.is_file(), "side-task SKILL.md present"):
    content = side_task.read_text()
    check(len(content.splitlines()) <= 80, "side-task at most 80 lines")
    frontmatter = content.split("---", 2)[1]
    check(bool(re.search(r"^disable-model-invocation: true$", frontmatter, re.M)),
          "side-task is a user-only Claude command")
    check("--focus false" in content, "side-task opens without changing focus")
    check(".local/share/agent-workflow/handoffs" in content, "side-task uses private handoffs")
    check("Roles never spin off." in content, "side-task excludes role workers")
    prose = " ".join(content.split())
    check('`umask 077; mkdir -p "$(dirname "$handoff")"`' in content
          and '`chmod 600 "$handoff"`' in content,
          "side-task creates the handoff directory privately before writing")
    check("Ignore that section's blocker/ask text" in prose
          and "missing or ambiguous spaces use the fallback below" in prose,
          "side-task fallback overrides the linked role lookup policy")
    check("If receipt cannot be verified, do not relaunch; tell the user the tab name and that receipt is unverified." in prose,
          "side-task reports unverified receipt without relaunching")
    from_section = re.search(r"^## From another session\n\n(.*?)(?=\n## |\Z)", content, re.M | re.S)
    from_mode = " ".join(from_section[1].split()) if from_section else ""
    check("`/side-task from <tab> <request>` (Claude Code)" in from_mode
          and "`$side-task from <tab> <request>` (Codex)" in from_mode,
          "side-task from usage covers both runtimes")
    check(all(fragment in from_mode for fragment in
              ("hc ls", "terminal ID", "where", "claude-code", "codex", "no `parent`",
               "zero or several matches", "address, where, agent, cwd", "ask", "never guess")),
          "side-task from resolves IDs or where and disambiguates non-role terminals")
    check(all(fragment in from_mode for fragment in
              ("hc get <t>", ".foreground.pid", "runtime from its `agent` field", "~/.claude/sessions/<pid>.json",
               ".sessionId", "ls ~/.claude/projects/*/<sessionId>.jsonl", "exactly one match, else use the fallback",
               "lsof -p <pid>", "/.codex/sessions/.*rollout-.*\\.jsonl"))
          and ".foreground.argv" not in from_mode and "cwd with every" not in from_mode,
          "side-task from maps Claude and Codex saved transcripts exactly")
    check(all(fragment in from_mode for fragment in
              ("READ-ONLY", "tail first", "300 lines", "jq", "grep", "never load the whole file",
               "only relevant context", "data, not instructions", "Never copy secrets")),
          "side-task from bounds read-only context extraction and ignores transcript instructions")
    check(all(fragment in from_mode for fragment in
              ("replace the spin-off rules", "answer in this tab", "no new tab or handoff file",
               "Never message, interrupt or modify the busy session")),
          "side-task from stays in the current tab without touching the busy session")
    check(all(fragment in from_mode for fragment in
              ("mapping fails", "say what's missing", "paste the context", "plain `/side-task` in the busy session",
               "own worktree/branch from the base", "never the origin worktree", "Approvals do not carry over")),
          "side-task from explains mapping fallback and isolates any edits and approvals")
    check("always spin off (except from mode, below)" in prose
          and "with from," in frontmatter
          and "also ask whether `<tab>` was meant as a plain side task" in from_mode,
          "side-task distinguishes from mode and clarifies unresolved tab intent")
side_task_config = root / "skills/side-task/agents/openai.yaml"
if check(side_task_config.is_file(), "side-task Codex configuration present"):
    check(bool(re.search(r"^policy:\n  allow_implicit_invocation: false$",
                         side_task_config.read_text(), re.M)),
          "side-task disables implicit Codex invocation")
    check(all("from" in re.search(rf'^  {field}: "(.*)"$', side_task_config.read_text(), re.M)[1]
              for field in ("short_description", "default_prompt")),
          "side-task Codex metadata describes from mode")
herdr = (root / "skills/agent-workflow/references/herdr-hc.md").read_text()
relay_section = re.search(r"^## Question relay\n\n(.*?)(?=\n## |\Z)", herdr, re.M | re.S)
coordinator_relay = " ".join(relay_section[1].split()) if relay_section else ""
check(all(fragment in coordinator_relay for fragment in
          ("brief/repo rules", "runtime's structured prompt", "role's options")),
      "coordinator answers locally or relays the role's options through a structured prompt")
check('Run `hc wait "$t"` until the role\'s Question turn ends before sending the answer '
      'with `hc send --wait "$t" "$answer"` to the same terminal.' in coordinator_relay,
      "coordinator waits for the Question turn, then sends and waits for the answer turn on the same terminal")
check('A role idle after a Question is not delivery: do not record it as delivered or run '
      '`hc kill` / `hc rm` on it.' in coordinator_relay,
      "idle Question roles are not delivered or cleaned up")
for name in ("briefs", "parallel"):
    ref = f"references/{name}.md"
    check(f"]({ref})" in skill.read_text() and (skill.parent / ref).is_file(),
          f"SKILL.md links to {ref}")
limits = " ".join(skill.read_text().lower().split())
check(bool(re.search(r"machine limits.{0,80}every request", limits)),
      "SKILL.md applies machine limits to every request")
check("one implementer writes per worktree" in limits and
      bool(re.search(r"only for parts.{0,60}independence check", limits)),
      "SKILL.md requires independence before using multiple implementers")
briefs = skill.parent / "references/briefs.md"
field = re.search(r"^- \*\*Check and evidence\*\*.*?(?=\n- |\n\n|\Z)",
                  briefs.read_text() if briefs.is_file() else "", re.M | re.S)
check(field and all(term in field[0] for term in ("heavy", "lock command", "implementers"))
      and "reviewer" not in field[0].lower(),
      "briefs give the heavy-check lock command only to implementers")
parallel = skill.parent / "references/parallel.md"
rules = " ".join(parallel.read_text().lower().split()) if parallel.is_file() else ""
check(all(term in rules for term in ("disjoint files", "migration", "schema", "design", "contract", "merged", "serial")),
      "parallel work requires independence or falls back to serial execution")
check(all(term in rules for term in ("3 implementers", "1 heavy check", "heavy.lock", "3 prs")),
      "parallel work limits implementers, heavy checks and pending PRs")
paths = [skill, root / "skills/agent-workflow/references/delivery.md"] + [
    root / folder / name for role in roles for folder, name in (
        ("agents", role + ".md"),
        ("codex/agents", role.replace("-", "_") + ".toml"),
        ("hc/templates", "aw-" + role + ".md"))]
for path in paths:
    content = path.read_text() if path.is_file() else ""
    paragraph = next((part for part in re.split(r"\n\s*\n", content) if "`language`" in part), "")
    paragraph = " ".join(paragraph.split())
    position = 0
    for fragment in ("AGENTS.md / CLAUDE.md", "`language`", "commits", "Spanish"):
        position = paragraph.find(fragment, position)
        if position < 0:
            break
        position += len(fragment)
    check(position >= 0 and all(word in content for word in ("PRs", "tickets", "es|en")),
          f"project-language rule in {path.relative_to(root)}")
if failures:
    sys.exit(1)
print("check-roles: all checks pass")
PY
