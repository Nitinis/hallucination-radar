# Install in OpenCode

Status: **configured per official docs, not yet tested end to end in OpenCode.**
Docs checked 2026-12-10: [MCP servers](https://opencode.ai/docs/mcp-servers), [Config](https://opencode.ai/docs/config), [Skills](https://opencode.ai/docs/skills/).

## Rules (same in every guide)

- Nothing is published to PyPI. Install from your local clone: `py -3.12 -m venv .venv`, `.\.venv\Scripts\Activate.ps1`, `python -m pip install -e redactor`, `python -m pip install -e mcp-server`. Command: `<repo>\.venv\Scripts\halradar-mcp.exe` (fallback: `python.exe` with args `-m halradar_mcp`). macOS/Linux: `<repo>/.venv/bin/halradar-mcp`. More: [README.md](README.md).
- The API key is issued by hand with `python -m app.cli create-user` and `issue-key` (in `backend/`). It must belong to a **NON-moderator** user.
- Put the config in the USER-level (global) file. Never commit a project `opencode.json` that holds the key.
- Revoke: `python -m app.cli list-keys --handle NAME`, then `python -m app.cli revoke-key --key-id ID`. Remove the key from the config.
- Meko is off.
- **Never auto-approve `submit_report`.** If your client cannot ask you questions (MCP elicitation), the server cannot check that you said yes: only the client's own approval prompt protects you, and the server then sends private reports only. For the strict mode set `HALRADAR_REQUIRE_ELICITATION=1` in the config `env`: the server then refuses to send unless the client can ask you. Which clients can ask is UNVERIFIED for all four.

## Step A. Skill

The skill folder must be named `hallucination-radar`. OpenCode reads (per the Skills page) global `~/.config/opencode/skills`, plus `~/.claude/skills` and `~/.agents/skills`; project `.opencode/skills`, plus `.claude/skills` and `.agents/skills`.

Windows (reading `~` as `%USERPROFILE%` is UNVERIFIED; the docs show only `~`):
```
New-Item -ItemType Directory -Force "$env:USERPROFILE\.config\opencode\skills\hallucination-radar"
Copy-Item skill\SKILL.md "$env:USERPROFILE\.config\opencode\skills\hallucination-radar\SKILL.md"
```
macOS/Linux: `mkdir -p ~/.config/opencode/skills/hallucination-radar && cp skill/SKILL.md ~/.config/opencode/skills/hallucination-radar/`.
If you already installed it at `~/.claude/skills/hallucination-radar/` for Claude Code, OpenCode reads that too. Do not install twice.

## Step B. MCP server (global config)

Global file: `~/.config/opencode/opencode.json` or `.jsonc`. UNVERIFIED: the Windows per-user path. The Config page shows `~` only. `%ProgramData%\opencode` is the machine-wide folder, not for keys. Safest: let the CLI write the global file:
```
opencode mcp add hallucination-radar --global --env HALRADAR_API_URL=http://127.0.0.1:8000 --env HALRADAR_API_KEY=<YOUR_HALRADAR_API_KEY> -- C:\path\to\hallucination-radar\.venv\Scripts\halradar-mcp.exe
```
Or by hand. The shape differs from other clients: servers sit under `mcp.servers`, `command` is an array, env is named `environment` (same shape in `adapters/opencode/README.md`):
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
The docs allow `"HALRADAR_API_KEY": "{env:HALRADAR_API_KEY}"`, which keeps the key in your user environment and out of the file. Prefer that.

## Step C. Check

1. Run `opencode mcp list`. Expect `hallucination-radar  connected`.
2. Start OpenCode and ask: "Use check_claim on: requests.get has a retries= argument." OpenCode names tools `<server>_<tool>`, so look for `hallucination-radar_check_claim`.

UNVERIFIED: the docs describe a "V2" config shape; older OpenCode versions may differ. OpenCode probes for the 2026-07-28 MCP revision first; if startup is slow, the docs say to set `"protocol": "legacy"` on the server.
