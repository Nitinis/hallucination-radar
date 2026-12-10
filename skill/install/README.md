# Install guides

One guide per client. Each guide repeats the shared rules below. Privacy: [docs/privacy.md](../../docs/privacy.md). Sample configs: `adapters/<client>/`.

| Client | Guide | Status |
|---|---|---|
| Claude Code | [claude-code.md](claude-code.md) | Configured per official docs, not yet tested end to end in that client |
| OpenCode | [opencode.md](opencode.md) | Configured per official docs, not yet tested end to end in that client |
| Kiro | [kiro.md](kiro.md) | Configured per official docs, not yet tested end to end in that client |
| Cursor | [cursor.md](cursor.md) | UNTESTED. Cursor docs could not be verified |

An install script is not built yet.

## Shared rules

1. **Nothing is published to PyPI.** Install from your local clone of this repo. There is no `pip install halradar-mcp` and no `uvx` package.
2. **Install the server** (Windows PowerShell, repo root `hallucination-radar\`, Python 3.12):
   ```
   py -3.12 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -e redactor
   python -m pip install -e mcp-server
   ```
   Optional exact versions: run `python -m pip install -r mcp-server/requirements.lock.txt` first.
   Command for client configs: `<repo>\.venv\Scripts\halradar-mcp.exe`, no arguments. Fallback: command `<repo>\.venv\Scripts\python.exe`, args `["-m", "halradar_mcp"]`.
   macOS/Linux: `python3.12 -m venv .venv`, `source .venv/bin/activate`, the same two installs, command `<repo>/.venv/bin/halradar-mcp`.
3. **API key.** Issued by hand by whoever runs the backend (in `backend/`): `python -m app.cli create-user --handle NAME`, then `python -m app.cli issue-key --handle NAME`. The key must belong to a **NON-moderator** user. Never pass `--moderator`. A moderator key can read private reports.
4. **Put the config in the USER-level file, never in a repo.** The key is plain text. Never commit a project file (`.mcp.json`, `.kiro/settings/mcp.json`, `opencode.json`, `.cursor/mcp.json`) that holds it.
5. **Revoke a key** (in `backend/`): `python -m app.cli list-keys` (shows ids, never keys), then `python -m app.cli revoke-key --key-id ID`. Then delete the key from the client config.
6. **Meko is off.** The server talks only to the Radar backend.
7. **The skill folder must be named `hallucination-radar`.** `skill/SKILL.md` has `name: hallucination-radar`, and the [Agent Skills spec](https://agentskills.io/specification) says the name must match its folder. The repo folder is `skill/`, so copy the file to `<skills>\hallucination-radar\SKILL.md`. Do not copy the folder under the name `skill`.
8. Backend URL default `http://127.0.0.1:8000`; a non-local URL must be `https://`. Registry check is off. See `docs/installation.md`.
