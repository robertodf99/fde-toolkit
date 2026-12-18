# FDE Toolkit

Repository of packages for working with agents.
To add or change packages, read [PLAYBOOK.md](PLAYBOOK.md).

To install or configure packages, follow [INSTALL.md](INSTALL.md).

- [Agent Workflow](packages/agent-workflow/): a shared way of working with agents in Claude Code and Codex through Herdr Core.
- [Hook Me Up](packages/hook-me-up/): answer Claude Code and Codex (terminal, Codex app or T3 Code) from native macOS notifications.
- [PRD Twin](packages/prd-twin/): a YAML-based PRD and architecture graph with validation, SQLite indexing and an interactive HTML view.
- [Mail Guard](packages/mail-guard/): review Gmail drafts with local rules and Claude Code before sending in Chrome.

To work with Agent Workflow, first read
`packages/agent-workflow/skills/agent-workflow/SKILL.md` and the relevant
references. Each project's business rules, architecture and validation belong
to its own instructions. Profiles and private state stay outside this repository.
