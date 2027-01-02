#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
python3 - "$root" <<'PY'
from pathlib import Path
import re
import shlex
import sys
from urllib.parse import unquote, urlsplit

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
        native_path = root / f"agents/{role}.md"
        native = markdown(native_path)
        hc_path = root / f"hc/templates/aw-{role}.md"
        hc = markdown(hc_path)
        toml = (root / f"codex/agents/{role.replace('-', '_')}.toml").read_text()
        body = re.search(r'developer_instructions = """\n(.*?)\n"""', toml, re.S)
        check(hc.count(question_relay) == 1, f"{role}: decision relay ends the turn and resumes in the same session")
        shared_hc = hc.replace(question_relay + "\n\n", "", 1)
        check(body is not None and native == shared_hc == body[1].strip(),
              f"{role}: shared body parity across three runtimes, apart from the Herdr decision relay")
        effort = {"implementer-simple": "medium", "implementer-sensitive": "xhigh",
                  "reviewer": "xhigh"}.get(role, "high")
        claude_fields = native_path.read_text().split("---", 2)[1].splitlines()
        codex_fields = toml.split("developer_instructions", 1)[0].splitlines()
        check("model: claude-opus-5-6" in claude_fields and f"effort: {effort}" in claude_fields
              and 'model = "gpt-6.3-astra"' in codex_fields and f'model_reasoning_effort = "{effort}"' in codex_fields,
              f"{role}: native model and effort")
        command = hc_path.read_text().split("command: ", 1)[1].splitlines()[0]
        tab_argv = command.split(" ")
        check(tab_argv[:2] == ["env", "HOOK_ME_UP_QUIET=1"], f"{role}: quiet Herdr worker")
        check(all(tab_argv) and len(tab_argv) == len(shlex.split(command)),
              f"{role}: single-space argv split without quoted arguments")
        if role.startswith("implementer"):
            check("-m gpt-6.3-astra" in command and f"-c model_reasoning_effort={effort}" in command,
                  f"{role}: Herdr Codex model and effort")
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
            check(flags.get("--model") == "claude-opus-5-6" and flags.get("--effort") == effort and flags.get("--permission-mode") == "dontAsk",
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
    check(bool(re.search(r"^description: \S", skill.read_text(), re.M)), "skill description present")
for name in ("briefs", "claude-code", "codex", "delivery", "herdr-hc", "parallel", "roles", "superpowers", "unattended"):
    check((skill.parent / f"references/{name}.md").is_file(), f"{name}.md present")
check((skill.parent / "agents/openai.yaml").is_file(), "Codex skill metadata present")

# Check inline links and reference definitions against local paths and Markdown headings.
def prose(path):
    return re.sub(r"^(`{3,}|~{3,})[^\n]*\n.*?^\1[ \t]*$", "", path.read_text(), flags=re.M | re.S)

def anchors(path):
    result = set()
    for title in re.findall(r"^#{1,6}\s+(.+)$", prose(path), re.M):
        slug = re.sub(r"[^\w -]", "", title.strip().lower()).replace(" ", "-")
        anchor, n = slug, 0
        while anchor in result:
            n += 1
            anchor = f"{slug}-{n}"
        result.add(anchor)
    return result

broken = []
for path in sorted(root.rglob("*.md")):
    content = re.sub(r"`[^`\n]*`", "", prose(path))
    for link in re.findall(r"(?:\]\(|^ {0,3}\[[^\]\n]+\]:\s*)<?([^\s)>]+)", content, re.M):
        url = urlsplit(link)
        if url.scheme or url.netloc or url.path.startswith("/"):
            continue
        target = path.parent / unquote(url.path) if url.path else path
        if not target.exists() or (url.fragment and
                (not target.is_file() or unquote(url.fragment) not in anchors(target))):
            broken.append(f"{path.relative_to(root)} -> {link}")
check(not broken, "relative Markdown links and anchors resolve" + "".join(f"\n  {item}" for item in broken))

paths = [skill.parent / "references/delivery.md"] + [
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
