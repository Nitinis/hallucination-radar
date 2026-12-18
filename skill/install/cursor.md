# Install in Cursor (UNTESTED)

Status: **UNTESTED. Every Cursor fact below is UNVERIFIED.** Reason: on 2026-12-09 every Cursor docs URL answered HTTP 308 to another host, which was not followed. URLs tried: https://cursor.com/docs/skills, https://cursor.com/docs/context/mcp, https://cursor.com/help/customization/skills, https://cursor.com/help/customization/mcp, https://docs.cursor.com/context/mcp. Open them in a browser first. The paths below come from search snippets and a [forum post](https://forum.cursor.com/t/how-to-use-agent-skills-in-cursor-ide/149860/3), not from official pages.

## Rules (same in every guide)

- Nothing is published to PyPI. Install from your local clone: `py -3.12 -m venv .venv`, `.\.venv\Scripts\Activate.ps1`, `python -m pip install -e redactor`, `python -m pip install -e mcp-server`. Command: `<repo>\.venv\Scripts\halradar-mcp.exe` (fallback: `python.exe` with args `-m halradar_mcp`). macOS/Linux: `<repo>/.venv/bin/halradar-mcp`. More: [README.md](README.md).
- The API key is issued by hand with `python -m app.cli create-user` and `issue-key` (in `backend/`). It must belong to a **NON-moderator** user.
- Put the config in the USER-level file. Never commit `.cursor/mcp.json` with the key.
- Revoke: `python -m app.cli list-keys --handle NAME`, then `python -m app.cli revoke-key --key-id ID`. Remove the key from the config.
- Meko is off.
- **Never auto-approve `submit_report`.** If your client cannot ask you questions (MCP elicitation), the server cannot check that you said yes: only the client's own approval prompt protects you, and the server then sends private reports only. For the strict mode set `HALRADAR_REQUIRE_ELICITATION=1` in the config `env`: the server then refuses to send unless the client can ask you. Which clients can ask is UNVERIFIED for all four.

## Step A. Skill (UNVERIFIED)

Reported paths: user `~/.cursor/skills/<name>/`, project `.cursor/skills/<name>/`. The folder must be named `hallucination-radar`.
```
New-Item -ItemType Directory -Force "$env:USERPROFILE\.cursor\skills\hallucination-radar"
Copy-Item skill\SKILL.md "$env:USERPROFILE\.cursor\skills\hallucination-radar\SKILL.md"
```

## Step B. MCP server (UNVERIFIED)

Reported file: `~/.cursor/mcp.json` (Windows `%USERPROFILE%\.cursor\mcp.json`). Reported shape: `mcpServers` with `command`, `args`, `env`. Sample: `adapters/cursor/mcp.json`.
```json
{
  "mcpServers": {
    "hallucination-radar": {
      "command": "C:\\path\\to\\hallucination-radar\\.venv\\Scripts\\halradar-mcp.exe",
      "args": [],
      "env": {
        "HALRADAR_API_URL": "http://127.0.0.1:8000",
        "HALRADAR_API_KEY": "<YOUR_HALRADAR_API_KEY>"
      }
    }
  }
}
```

## Step C. Check (UNVERIFIED)

Restart Cursor, open its MCP settings, look for `hallucination-radar` with five tools. If it is missing, the path or shape is wrong.
