# Personal add-ons

Add-ons are personal, optional skills that tune Agent Workflow. They are not
installed by `install.sh` or enforced by the methodology, which works without
them. Each person chooses which add-ons to link. This folder lets team members
share their own skills without making them part of the shared standard.

## Available add-ons

- [project-context](project-context/SKILL.md): consult project documents, meeting notes and public sources before answering functional questions or planning work that depends on them.

## Opt in

Use a stable checkout at `~/fde-toolkit`, not a worktree or `/tmp`: removing the
checkout breaks the links. Choose Claude, Codex or both. These commands check
that each destination is free, including broken symlinks, before linking it:

```sh
addon="$HOME/fde-toolkit/methodology/agent-workflow/addons/project-context"
mkdir -p "$HOME/.claude/skills" "$HOME/.codex/skills"

# Claude
[ ! -e "$HOME/.claude/skills/project-context" ] &&
  [ ! -L "$HOME/.claude/skills/project-context" ] &&
  ln -s "$addon" "$HOME/.claude/skills/project-context"

# Codex
[ ! -e "$HOME/.codex/skills/project-context" ] &&
  [ ! -L "$HOME/.codex/skills/project-context" ] &&
  ln -s "$addon" "$HOME/.codex/skills/project-context"
```

If a destination exists, leave it in place and review it before proceeding.
To opt out, remove only the symlink (no trailing slash), leaving its source intact:

```sh
[ -L "$HOME/.claude/skills/project-context" ] && rm "$HOME/.claude/skills/project-context"
[ -L "$HOME/.codex/skills/project-context" ] && rm "$HOME/.codex/skills/project-context"
```

## Share an add-on

Add a folder at `methodology/agent-workflow/addons/<name>/` with a `SKILL.md`.
Its YAML frontmatter needs `name` and a `description` that says when it triggers.
Keep the content generic; read private values such as paths and IDs from the
project's private profile, never commit them. Add a one-line entry to the list
above. Sharing an add-on does not install it for anyone else.
