# Skill and MCP client research (Phase 1)

Date: 2026-12-09. Research only. Every fact has a URL. Items I could not read on an official page are marked UNVERIFIED.

## 1. Agent Skills / SKILL.md format
Source: open spec at https://agentskills.io/specification (the format Claude Code, OpenCode, Kiro and Cursor all say they follow).

- Layout: `skill-name/SKILL.md` (required) plus optional `scripts/` (executable code), `references/` (docs loaded on demand), `assets/` (templates, data).
- Frontmatter (YAML) fields:
  - `name` required. 1-64 chars, `a-z 0-9 -`, no leading/trailing/double hyphen, must match the parent folder name.
  - `description` required. 1-1024 chars. Say what it does and when to use it.
  - `license` optional. `compatibility` optional (max 500 chars). `metadata` optional (string-to-string map).
  - `allowed-tools` optional, space-separated, marked experimental.
- Progressive loading: name+description at startup (~100 tokens); body when activated (<5000 tokens advised, <500 lines); other files on demand. Keep file references one level deep.
- Validate: `skills-ref validate ./my-skill` (https://github.com/agentskills/agentskills/tree/main/skills-ref).
- Origin: Anthropic Agent Skills, now documented as an open standard at agentskills.io. UNVERIFIED: who owns the spec today; I did not open https://agentskills.io/home or the GitHub org page. Cursor calls it "an open standard" (search snippet of https://cursor.com/docs/skills).
- Claude Code adds its own frontmatter beyond the spec; OpenCode ignores `license`/`compatibility` and uses `disable-model-invocation`, `metadata.opencode/autoinvoke` (https://opencode.ai/docs/skills/). So keep our SKILL.md to spec fields only.

## 2. Per client

| | Claude Code | Cursor | OpenCode | Kiro |
|---|---|---|---|---|
| SKILL.md native | Yes | Yes (UNVERIFIED, see below) | Yes | Yes |
| Project skills | `.claude/skills/<name>/SKILL.md` | `.cursor/skills/<name>/` (UNVERIFIED) | `.opencode/skills/`, also `.claude/skills`, `.agents/skills` | `.kiro/skills/` (CLI 3.7.1+ also `.agents/skills/`) |
| User skills | `~/.claude/skills/<name>/SKILL.md` | `~/.cursor/skills/<name>/` (UNVERIFIED) | `~/.config/opencode/skills`, also `~/.claude/skills`, `~/.agents/skills` | `~/.kiro/skills/` (IDE and CLI; not web/mobile) |
| MCP stdio | Yes | Yes (UNVERIFIED) | Yes (`type: local`) | Yes (`command`) |
| MCP HTTP | Yes (`type: http`) | Yes (UNVERIFIED) | Yes (`type: remote`) | Yes (`url`) |

Sources: Claude Code skills https://code.claude.com/docs/en/skills ; MCP https://code.claude.com/docs/en/mcp ; OpenCode https://opencode.ai/docs/skills/ , https://opencode.ai/docs/mcp-servers , https://opencode.ai/docs/config ; Kiro https://kiro.dev/docs/skills/ , https://kiro.dev/docs/mcp/configuration/ .

Useful consequence: one folder at `.claude/skills/<name>/` is read by Claude Code and OpenCode. Kiro reads `.agents/skills/` only in CLI 3.7.1+. A single install target does not cover all four.

### Claude Code
- Skill paths: personal `~/.claude/skills/<skill-name>/SKILL.md`, project `.claude/skills/<skill-name>/SKILL.md`. Reserved folder name `synced`. (https://code.claude.com/docs/en/skills)
- MCP: scopes local, project, user. Project file is `.mcp.json` at the repo root (key `mcpServers`). Local and user entries live in `~/.claude.json`. (https://code.claude.com/docs/en/mcp)
- CLI: `claude mcp add --transport http <name> <url>`; stdio: `claude mcp add --transport stdio <name> -- <command> <args>`; `--scope project|user`. Everything after `--` goes to the server.
- JSON `type` accepts `http` or `streamable-http`. An entry with `url` but no `type` is an error (read as stdio and skipped). SSE is `type: sse` (legacy).
- Project `.mcp.json` servers need user approval on first use.
- Windows: on exit Claude Code closes stdin, then kills the process tree after 300 ms (v2.1.296+; earlier killed at once). UNVERIFIED: whether native Windows needs a `cmd /c` wrapper for `npx`; not found on the page. `uvx` is a real .exe so it should not need one, but I did not see that stated.
- Shape (from the docs' `mcpServers` key and `type` rule):
```json
{ "mcpServers": { "hallucination-radar": { "type": "stdio", "command": "uvx", "args": ["hallucination-radar-mcp"] } } }
```
  (`type: stdio` is my inference from "no type means stdio"; the package name is a placeholder.)

### Cursor
UNVERIFIED primary source. Every fetch of cursor.com/docs/*, cursor.com/help/*, docs.cursor.com/* returned HTTP 308 to a different host (docs.grok.com or cursor.com/docs) that I did not follow. Tried: https://cursor.com/docs/skills , https://cursor.com/docs/context/mcp , https://cursor.com/help/customization/skills , https://cursor.com/help/customization/mcp , https://docs.cursor.com/context/mcp . What I have is search snippets only:
- Skills are an open standard; skills package knowledge agents use (snippet of https://cursor.com/docs/skills). Paths `.cursor/skills/my-skill/` and `~/.cursor/skills/my-skill/` (snippet of https://forum.cursor.com/t/how-to-use-agent-skills-in-cursor-ide/149860/3, a forum page on cursor.com). Agent SDK also loads `.cursor/skills/<name>/SKILL.md` (snippet of https://cursor.com/docs/agent-sdk/reference/skills).
- MCP: servers are installed from the Customize page or set in `mcp.json` (snippet of https://cursor.com/docs/mcp). Servers can be written in any language that prints to stdout or serves HTTP (snippet of https://docs.cursor.com/context/mcp).
- NOT confirmed from an official page: exact file paths for `mcp.json` (commonly `~/.cursor/mcp.json` and `.cursor/mcp.json`), JSON shape, and Windows notes. Re-check in a browser before writing install code.
- Closest non-skill feature: rules (`.cursor/rules`, `.cursorrules`). Not equal to a skill: always-on or glob-scoped instructions, no on-demand loading with scripts. UNVERIFIED: not read on an official page.

### OpenCode
- Skills: see table. Search runs from the current dir up to the filesystem root. Skill ID comes from the path, not frontmatter `name`. A skill needs a `description` or it is not advertised. The model loads it via a `skill` tool. (https://opencode.ai/docs/skills/)
- Extra skill sources: `skills` array in `opencode.json(c)`.
- Config files: global `~/.config/opencode/opencode.json(c)`; project `opencode.json(c)` or `.opencode/opencode.json(c)`; Windows system dir `%ProgramData%\opencode`. (https://opencode.ai/docs/config) UNVERIFIED: the Windows per-user path for the global file; the page only shows `~`.
- MCP shape (docs say "V2"):
```jsonc
{ "$schema": "https://opencode.ai/config.json",
  "mcp": { "servers": {
    "hallucination-radar": { "type": "local", "command": ["uvx", "hallucination-radar-mcp"] },
    "remote-one": { "type": "remote", "url": "https://mcp.example.com/mcp" } } } }
```
  CLI: `opencode mcp add <name> --url <url>`; stdio: `opencode mcp add <name> -- <command...>`; `--global`. Remote uses OAuth by default. (https://opencode.ai/docs/mcp-servers) Note: the docs say V2 "does not place server names directly under `mcp`". Older versions may differ. UNVERIFIED: which OpenCode version users have.

### Kiro
- Skills: workspace `.kiro/skills/`, global `~/.kiro/skills/`. Workspace wins on same name. Activated automatically or by `/skill-name`. Import UI takes a GitHub/GitLab folder URL. (https://kiro.dev/docs/skills/)
- MCP files: workspace `.kiro/settings/mcp.json`, user `~/.kiro/settings/mcp.json`; merged, workspace wins. IDE and CLI share the user file. Saved changes hot-reload. (https://kiro.dev/docs/mcp/configuration/)
- Shape: top key `mcpServers`. Local: `command`, `args`, `env`, `disabled`, `autoApprove`, `disabledTools`. Remote: `url` (HTTPS; HTTP only for localhost), `headers`, `oauth`, etc. `${VAR}` expansion only for env vars approved in settings ("Mcp Approved Env Vars").
```json
{ "mcpServers": { "hallucination-radar": { "command": "uvx", "args": ["hallucination-radar-mcp"] } } }
```
- Windows: in Kiro CLI V2, a command that resolves on PATH to .exe/.com/.bat/.cmd gets arguments unchanged; other commands launch via `cmd.exe`. (same page)
- UNVERIFIED: whether Kiro states stdio vs "streamable HTTP" by name; the page only shows `command` and `url` forms.

## 3. Can a tool or skill read the conversation?
- Your assumption is right for MCP. A tool receives only its call arguments. The protocol gives a server no chat-history request. UNVERIFIED as a negative claim: I did not read the full spec for a "no history" statement. What I did read: the server-to-client request that exists is sampling, `sampling/createMessage`, where the server sends its own messages and the client's model answers; it needs the `sampling` capability, and the spec says a human SHOULD be able to deny it (https://modelcontextprotocol.io/specification/2025-06-18/client/sampling). That sends the server's prompt, not the user's chat.
- The Python SDK says v2 (MCP 2026-07-28 revision) removes server-initiated requests (https://py.sdk.modelcontextprotocol.io/whats-new/). So do not design around sampling.
- Skill: a SKILL.md is text the model reads. It can tell the model to pass an excerpt to a tool. A skill's `scripts/` run by the agent only see their own arguments.
- Client-specific exception, Claude Code only: hook commands receive `transcript_path`, "Path to conversation JSON" (may lag the current turn) (https://code.claude.com/docs/en/hooks). A hook script could read it. An MCP tool cannot. This is not portable. UNVERIFIED for Cursor, OpenCode, Kiro hooks.
- Plan: the model passes an excerpt in the tool argument. Keep the argument size small and say so in the SKILL.md.

## 4. Official Python MCP SDK
- Package `mcp` on PyPI. Current: 2.3.0 (sdist uploaded 2026-10-02), Python >=3.10, MIT. Python 3.12 is listed. (https://pypi.org/pypi/mcp/json)
- v2 is the stable line; `pip install mcp` installs 2.x. Docs: https://py.sdk.modelcontextprotocol.io/ .
- BREAKING: `FastMCP` is renamed `MCPServer`: `from mcp.server import MCPServer` (v1: `from mcp.server.fastmcp import FastMCP`). Decorators `@mcp.tool()`, `@mcp.resource()`, `@mcp.prompt()`; schema comes from type hints. (https://py.sdk.modelcontextprotocol.io/whats-new/) A `FastMCP` import will fail on v2. Decide: pin `mcp>=2,<3` and use `MCPServer`.
- UNVERIFIED: the exact `run()` call for stdio vs streamable HTTP in code. I saw only the CLI: `uv run mcp run server.py --transport streamable-http` (default endpoint `http://localhost:8000/mcp`) and `uv run mcp dev server.py` (https://pypi.org/pypi/mcp/json). Read https://py.sdk.modelcontextprotocol.io/get-started/ before coding.
- Transports: stdio, Streamable HTTP, SSE (same PyPI page).
- Testing:
  - MCP Inspector: `uv run mcp dev server.py` (needs the `mcp[cli]` extra and Node for the Inspector, UNVERIFIED Node need). Inspector repo: https://github.com/modelcontextprotocol/inspector
  - In-process: `mcp.Client` accepts the server object itself "in memory, no transport"; `await client.call_tool("add", {...})`, result in `.structured_content` (https://py.sdk.modelcontextprotocol.io/whats-new/).

## 5. Honest one-command installs
Assumes we publish a PyPI package (e.g. `hallucination-radar-mcp`, placeholder, not published).
- All clients: user needs `uv` installed (`uvx` is part of uv). UNVERIFIED: uv Windows install steps (not fetched).
- Claude Code: `claude mcp add --scope user hallucination-radar -- uvx hallucination-radar-mcp` (command form per https://code.claude.com/docs/en/mcp). Skill: copy folder to `~/.claude/skills/hallucination-radar/`.
- Kiro: no add command was confirmed for the IDE. Edit `~/.kiro/settings/mcp.json`. The CLI doc mentions `kiro-cli mcp add --name <server> --url <url>` for URL servers only (same Kiro page). Skill: copy to `~/.kiro/skills/`.
- OpenCode: `opencode mcp add hallucination-radar --global -- uvx hallucination-radar-mcp`. Skill: copy to `~/.config/opencode/skills/` or `~/.claude/skills/`.
- Cursor: paste JSON into `mcp.json` (path UNVERIFIED); skill copy to `~/.cursor/skills/` (UNVERIFIED).
- NOT possible / not shown by sources:
  - One command that installs skill and MCP into all four clients. Each has its own paths and config shape.
  - Pre-approval. Claude Code asks to approve project `.mcp.json`; Kiro prompts for env var approval; OpenCode remote servers need OAuth by default.
  - A skill cannot install an MCP server by itself. Not stated in any source; treat as untested.
  - Reading chat history (section 3).
- A small `install.py` that detects each client and writes the files is possible, but it must be tested per client first.

## 6. Risks and unknowns
1. Cursor docs unreachable (308 to another host). All Cursor facts UNVERIFIED. URLs tried in section 2.
2. Cursor/OpenCode/Kiro hooks and rules: UNVERIFIED.
3. Windows: Claude Code `npx` `cmd /c` need UNVERIFIED (https://code.claude.com/docs/en/mcp). OpenCode per-user config path on Windows UNVERIFIED (https://opencode.ai/docs/config). Kiro CLI V2 Windows launch rules are stated; IDE ones are not.
4. MCP Python SDK v2 renamed the API; most online examples use `FastMCP` and will not run. `run()` call and Inspector Node need UNVERIFIED (https://py.sdk.modelcontextprotocol.io/get-started/ not fetched).
5. OpenCode docs describe "V2" config; older installs may use a different `mcp` shape. UNVERIFIED version spread.
6. Docs change fast: the fetched pages mention versions up to Claude Code 2.1.296 and Kiro CLI 3.10.0. Pin and re-check at release.
7. Client skill-name rules differ: OpenCode uses the path as ID and does not enforce spec limits; keep the folder name equal to `name` in lowercase-hyphen form.
8. Model-passed excerpts can leak secrets into our backend. Needs redaction before any upload. Not a sourced fact; design risk.
9. agentskills.io home page and spec ownership not read (section 1).
