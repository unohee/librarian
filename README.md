# Librarian

**A self-hosted portal that unifies multiple local wikis scattered across projects into a single searchable interface.**

When each project keeps its own `wiki/` directory to accumulate knowledge, navigating across repos becomes tedious. Librarian reads each repo's wiki **in place, read-only** — no copies, no conversions — and exposes them through a unified web UI and an MCP server.

## Features

- 🌐 **Web portal** — FastAPI + Jinja2, sidebar navigation, unified full-text search, dark/light themes
- 🤖 **MCP server** — 7 tools for LLM agents (Claude Code, etc.) to query wikis directly
- 🔌 **Adapter pattern** — supports heterogeneous wiki formats:
  - `wiki_skill`: `SCHEMA.md` + `wiki/{entities,concepts,sources,topics,syntheses}` layout (inspired by [Karpathy's LLM Wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f))
  - `mkdocs`: `mkdocs.yml` + numbered-prefix directory layout
- 🛠 **CLI** — `librarian init/register/lint` for scaffolding, registering, and static checking
- 🔗 **Cross-reference resolution** — Obsidian-style `[[wiki-link]]` and relative Markdown links both rewritten to proper URLs
- 🔍 **In-memory TF-IDF full-text search** — no external index needed for a few hundred pages

## Requirements

- Python 3.12+
- macOS / Linux (Windows is untested)

## Installation

```bash
git clone https://github.com/unohee/librarian.git
cd librarian

# with uv (recommended)
uv venv
source .venv/bin/activate
uv pip install -e .

# or plain pip
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Configuration

Copy the example config and edit it to match your setup:

```bash
cp config.example.yaml config.yaml
$EDITOR config.yaml
```

`config.yaml` is gitignored so your actual wiki paths and names never leak.

```yaml
scan_root: ~/dev          # root to auto-discover wikis under

wikis:                    # explicit registrations override auto-discovery
  MyProject:
    path: ~/dev/MyProject/wiki
    adapter: wiki_skill   # wiki_skill | mkdocs
    display_name: "My Project"

server:
  host: "127.0.0.1"
  port: 8800
```

## Running

### Web portal
```bash
python -m librarian
# → http://localhost:8800
```

For hot-reload during development:
```bash
LIBRARIAN_DEV=1 python -m librarian
```

### CLI
```bash
# scaffold a new wiki and auto-register it
librarian init ~/dev/MyNewProject/wiki \
    --name MyNewProject \
    --domain "Research wiki for my new project"

# register an existing wiki only
librarian register ~/dev/SomeProject/wiki --name SomeProject

# unregister
librarian register --remove SomeProject

# static lint (broken links, orphan pages, missing frontmatter)
librarian lint
librarian lint --wiki MyProject
```

### MCP server (Claude Code integration)

Add to `~/.claude/mcp.json`:
```json
{
  "mcpServers": {
    "librarian": {
      "type": "stdio",
      "command": "/absolute/path/to/librarian/.venv/bin/python",
      "args": ["-c", "from librarian.mcp_server import mcp; mcp.run()"],
      "cwd": "/absolute/path/to/librarian"
    }
  }
}
```

Exposed tools:

| Tool | Purpose |
|------|---------|
| `search_wiki(query, wiki?)` | Full-text keyword search |
| `read_wiki_page(wiki, path)` | Read a page's full content |
| `list_wiki_pages(wiki, category?)` | List pages (filterable by category) |
| `list_wikis()` | Overview of registered wikis |
| `init_wiki(path, name, ...)` | Scaffold a new wiki |
| `register_wiki(path, name?, adapter?)` | Register an existing wiki |
| `lint_wiki(wiki?)` | Static checks |

## Always-on (macOS launchd)

To auto-start on login, create `~/Library/LaunchAgents/com.librarian.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.librarian</string>
    <key>ProgramArguments</key>
    <array>
        <string>/absolute/path/to/librarian/.venv/bin/python</string>
        <string>-m</string>
        <string>librarian</string>
    </array>
    <key>WorkingDirectory</key>
    <string>/absolute/path/to/librarian</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>/absolute/path/to/librarian/logs/librarian.log</string>
    <key>StandardErrorPath</key>
    <string>/absolute/path/to/librarian/logs/librarian.error.log</string>
</dict>
</plist>
```

```bash
launchctl load ~/Library/LaunchAgents/com.librarian.plist
# check status
launchctl list | grep librarian
# restart
launchctl kickstart -k gui/$(id -u)/com.librarian
```

## Architecture

```
[Browser / Claude Code]
         │
         ▼
[FastAPI server + MCP server]
         │
         ├── Discovery      (scan for wikis under scan_root)
         ├── Registry       (name → adapter mapping)
         ├── Adapters
         │   ├── WikiSkill  (SCHEMA.md + wiki/)
         │   └── MkDocs     (mkdocs.yml)
         ├── Renderer       (Markdown → HTML, link rewriting)
         └── Search         (in-memory TF-IDF inverted index)
```

**Source of truth stays immutable**: each wiki's `.md` files are only read. No caches, no copies, no generated artifacts in place of the originals.

## Contributing

PRs welcome. To add support for a new wiki format (Obsidian Vault, Notion export, Docusaurus, …), implement the `WikiAdapter` ABC in `librarian/adapters/base.py`.

## License

MIT

## Inspiration

- [Karpathy's LLM Wiki pattern](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) — "the wiki is an accumulating artifact"
- Obsidian — `[[wiki-link]]` syntax and the backlinks model
- MkDocs Material — sidebar navigation UX
