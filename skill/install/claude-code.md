# Install in Claude Code

Status: **configured per official docs, not yet tested end to end in Claude Code.**
Docs checked 2026-12-10: [MCP](https://code.claude.com/docs/en/mcp), [Skills](https://code.claude.com/docs/en/skills).

## Rules (same in every guide)

- Nothing is published to PyPI. Install from your local clone: `py -3.12 -m venv .venv`, `.\.venv\Scripts\Activate.ps1`, `python -m pip install -e redactor`, `python -m pip install -e mcp-server`. Command: `<repo>\.venv\Scripts\halradar-mcp.exe` (fallback: `python.exe` with args `-m halradar_mcp`). macOS/Linux: `<repo>/.venv/bin/halradar-mcp`. More: [README.md](README.md).
- The API key is issued by hand with `python -m app.cli create-user` and `issue-key` (in `backend/`). It must belong to a **NON-moderator** user.
- Put the config in the USER-level file. Never commit a project file that holds the key.
- Revoke: `python -m app.cli list-keys --handle NAME`, then `python -m app.cli revoke-key --key-id ID`. Remove the key from the config.
- Meko is off.
- **Never auto-approve `submit_report`.** If your client cannot ask you questions (MCP elicitation), the server cannot check that you said yes: only the client's own approval prompt protects you, and the server then sends private reports only. For the strict mode set `HALRADAR_REQUIRE_ELICITATION=1` in the config `env`: the server then refuses to send unless the client can ask you. Which clients can ask is UNVERIFIED for all four.

## Step A. Skill

The skill folder must be named `hallucination-radar` (the `name` in `skill/SKILL.md` must match the folder).

Windows, from the repo root:
```
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\skills\hallucination-radar"
Copy-Item skill\SKILL.md "$env:USERPROFILE\.claude\skills\hallucination-radar\SKILL.md"
```
Project level: `<project>\.claude\skills\hallucination-radar\SKILL.md`.
macOS/Linux: `mkdir -p ~/.claude/skills/hallucination-radar && cp skill/SKILL.md ~/.claude/skills/hallucination-radar/`.

## Step B. MCP server (user scope)

Per the docs, user-scope servers are stored in `~/.claude.json` (Windows `%USERPROFILE%\.claude.json`). Add with the CLI. `--` separates Claude's options from the server command, and another option must sit between `--env` and the name:
```
claude mcp add --env HALRADAR_API_URL=http://127.0.0.1:8000 --env HALRADAR_API_KEY=<YOUR_HALRADAR_API_KEY> --scope user --transport stdio hallucination-radar -- C:\path\to\hallucination-radar\.venv\Scripts\halradar-mcp.exe
```
The key lands in shell history and in the process list. Prefer editing `.claude.json` by hand, or clear the history. The entry shape (sample: `adapters/claude-code/mcp-user-entry.json`):
```json
{
  "mcpServers": {
    "hallucination-radar": {
      "type": "stdio",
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
Do NOT use `--scope project`: it writes `.mcp.json` in the repo, which the docs say to commit.

## Step C. Check

1. Start the backend (`docs/installation.md`, step 4: in `backend/`, `python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000`). Run `claude`.
2. Run `/mcp`. The `hallucination-radar` row should show a checkmark. Or run `claude mcp list`.
3. Ask: "Use check_claim on: requests.get has a retries= argument." You should get a `status`. `API key rejected` means a wrong key. `Radar backend unreachable` means the backend is down.

Notes: on exit, Claude Code on Windows closes stdin, then ends the process tree after 300 ms (v2.1.296+). UNVERIFIED: whether a `.exe` ever needs a `cmd /c` wrapper; the page does not say.
