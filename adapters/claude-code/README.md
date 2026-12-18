# Claude Code adapter

Status: configured per official docs, not yet tested end to end in Claude Code.

- Guide: [skill/install/claude-code.md](../../skill/install/claude-code.md)
- Sample: `mcp-user-entry.json` (the `hallucination-radar` entry for the user scope, `~/.claude.json`).
- Skill: copy `skill/SKILL.md` to `~/.claude/skills/hallucination-radar/SKILL.md` (the folder name must be `hallucination-radar`).
- Put the key only in the user-level config. Never commit a project `.mcp.json` that holds it. The key must belong to a non-moderator user.
