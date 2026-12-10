# Install in Kiro

Status: **configured per official docs, not yet tested end to end in Kiro.**
Docs checked 2026-12-10: [MCP configuration](https://kiro.dev/docs/mcp/configuration/), [Skills](https://kiro.dev/docs/skills/).

## Rules (same in every guide)

- Nothing is published to PyPI. Install from your local clone: `py -3.12 -m venv .venv`, `.\.venv\Scripts\Activate.ps1`, `python -m pip install -e redactor`, `python -m pip install -e mcp-server`. Command: `<repo>\.venv\Scripts\halradar-mcp.exe` (fallback: `python.exe` with args `-m halradar_mcp`). macOS/Linux: `<repo>/.venv/bin/halradar-mcp`. More: [README.md](README.md).
- The API key is issued by hand with `python -m app.cli create-user` and `issue-key` (in `backend/`). It must belong to a **NON-moderator** user.
- Put the config in the USER-level file. Never commit `.kiro/settings/mcp.json` with the key.
- Revoke: `python -m app.cli list-keys --handle NAME`, then `python -m app.cli revoke-key --key-id ID`. Remove the key from the config.
- Meko is off.
- **Never auto-approve `submit_report`.** If your client cannot ask you questions (MCP elicitation), the server cannot check that you said yes: only the client's own approval prompt protects you, and the server then sends private reports only. For the strict mode set `HALRADAR_REQUIRE_ELICITATION=1` in the config `env`: the server then refuses to send unless the client can ask you. Which clients can ask is UNVERIFIED for all four.

## Step A. Skill

The skill folder must be named `hallucination-radar`. Global (IDE and CLI): `~/.kiro/skills/hallucination-radar/SKILL.md`. Workspace: `.kiro/skills/hallucination-radar/SKILL.md` (wins over global on the same name).

Windows, from the repo root:
```
New-Item -ItemType Directory -Force "$env:USERPROFILE\.kiro\skills\hallucination-radar"
Copy-Item skill\SKILL.md "$env:USERPROFILE\.kiro\skills\hallucination-radar\SKILL.md"
```
macOS/Linux: `mkdir -p ~/.kiro/skills/hallucination-radar && cp skill/SKILL.md ~/.kiro/skills/hallucination-radar/`.
Or in the IDE: Kiro panel, Agent Steering & Skills, `+`, Import a skill, Import skill from a folder (the folder must be named `hallucination-radar`).

## Step B. MCP server (user-level file)

File: `~/.kiro/settings/mcp.json` (Windows `%USERPROFILE%\.kiro\settings\mcp.json`). In the IDE, command palette: "Kiro: Open user MCP config (JSON)". Saving reloads the servers. Sample: `adapters/kiro/mcp.json`.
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
Do not put tools in `autoApprove`: `submit_report` must ask you. Kiro expands `${VAR}` only for variables approved under "Mcp Approved Env Vars"; a literal value needs no approval.

## Step C. Check

1. Open the Kiro panel and its MCP server list. `hallucination-radar` should show as connected with five tools. UNVERIFIED: exact wording of the status view; the docs describe the file, not that view.
2. Ask: "Use check_claim on: requests.get has a retries= argument."

## Known limitation (Phase 4): `submit_report` is declined in Kiro IDE
Seen in Kiro IDE on Windows, 2026-12-10, with a workspace-level config and a local backend. `check_claim`, `search_reports` and `preview_report` worked. `submit_report` failed three times, every time with `The user did not confirm. Nothing was sent.` Nothing was stored.
- Kiro tells the server that it supports elicitation, so the server sends its "Send this report to Hallucination Radar?" question. The answer comes back as declined or dismissed, never as accepted. This happened after the user had said yes in chat and the assistant had passed `user_confirmed=true`.
- `HALRADAR_REQUIRE_ELICITATION=0` does not help. That setting only applies when the client cannot ask. Here the client can ask and the answer is a decline, so the server refuses before it reads the setting.
- This is intended behavior: a declined question must never send. The consent logic in `mcp-server/src/halradar_mcp/server.py` stays as it is. Do not work around it by skipping the question.
- UNVERIFIED: whether Kiro shows the question at all, or declines it automatically. Also UNVERIFIED: whether a Kiro setting or a later Kiro version changes this. Until that is known, you cannot submit reports from Kiro IDE. Reading tools work.

Notes: in Kiro CLI V2 on Windows, a command that resolves to .exe/.com/.bat/.cmd gets its arguments unchanged. IDE rules are not stated. UNVERIFIED: whether the docs name stdio as a transport; they show `command` entries.
