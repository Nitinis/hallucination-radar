# OpenCode adapter

Status: configured per official docs, not yet tested end to end in OpenCode.

- Guide: [skill/install/opencode.md](../../skill/install/opencode.md). The sample config is inside the guide (Step B), not a separate file.
- Shape: OpenCode uses `mcp.servers`, a `command` array and `environment`:

```jsonc
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "hallucination-radar": {
        "type": "local",
        "command": ["C:\\path\\to\\hallucination-radar\\.venv\\Scripts\\halradar-mcp.exe"],
        "environment": {
          "HALRADAR_API_URL": "http://127.0.0.1:8000",
          "HALRADAR_API_KEY": "<YOUR_HALRADAR_API_KEY>"
        }
      }
    }
  }
}
```

- Skill: copy `skill/SKILL.md` to `~/.config/opencode/skills/hallucination-radar/SKILL.md` (the folder name must be `hallucination-radar`).
- Put the key only in the global config or in your user environment (`{env:HALRADAR_API_KEY}`). Never commit a project `opencode.json` that holds it. The key must belong to a non-moderator user.
