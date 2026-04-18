"""Librarian MCP server — lookup and manage wikis from Claude Code."""

from __future__ import annotations

from pathlib import Path

from mcp.server.fastmcp import FastMCP

from librarian.config import (
    WikiConfig,
    add_wiki_to_config,
    load_config,
)
from librarian.core.discovery import detect_adapter_type, discover_wikis
from librarian.core.linter import format_report, lint_all
from librarian.core.registry import WikiRegistry
from librarian.core.scaffolder import init_wiki as scaffolder_init
from librarian.core.search import SearchIndex

# Bootstrap state at import time.
config = load_config()
sources = discover_wikis(config)
registry = WikiRegistry(sources)
search_index = SearchIndex()
search_index.build(registry)

mcp = FastMCP(
    "librarian",
    instructions=(
        "Librarian is a unified search interface for local wiki knowledge bases. "
        "It serves wikis registered in config.yaml or auto-discovered under scan_root. "
        "Use list_wikis() to see what is available."
    ),
)


@mcp.tool()
def search_wiki(query: str, wiki: str = "") -> str:
    """Full-text search across wikis.

    Args:
        query: search terms (mixed languages supported)
        wiki: limit to one wiki (see list_wikis()); empty for all wikis
    """
    results = search_index.search(query, wiki_name=wiki if wiki else None, max_results=10)
    if not results:
        return f"No results for '{query}'."

    lines = [f"## Search results for '{query}' ({len(results)} hits)\n"]
    for r in results:
        tags = f" [{', '.join(r.page.tags)}]" if r.page.tags else ""
        lines.append(f"### [{r.page.wiki_name}] {r.page.title}{tags}")
        lines.append(f"path: {r.page.wiki_name}/{r.page.rel_path}")
        if r.snippet:
            snippet = r.snippet.replace("\n", " ").strip()
            if len(snippet) > 300:
                snippet = snippet[:300] + "..."
            lines.append(f"> {snippet}")
        lines.append("")

    return "\n".join(lines)


@mcp.tool()
def read_wiki_page(wiki: str, path: str) -> str:
    """Return the full content of a single page.

    Args:
        wiki: wiki name (see list_wikis())
        path: page path (e.g. "concepts/foo", "02-section/page", "index")
    """
    adapter = registry.get_adapter(wiki)
    if adapter is None:
        available = ", ".join(registry.wiki_names)
        return f"Wiki '{wiki}' not found. Available: {available}"

    page = adapter.read_page(path)
    if page is None:
        return f"Page '{path}' not found. Use list_wiki_pages to browse."

    header = f"# [{wiki}] {page.info.title}\n"
    if page.info.tags:
        header += f"tags: {', '.join(page.info.tags)}\n"
    if page.info.status:
        header += f"status: {page.info.status}\n"
    if page.info.updated:
        header += f"updated: {page.info.updated}\n"
    header += "---\n\n"

    return header + page.raw_markdown


@mcp.tool()
def list_wiki_pages(wiki: str, category: str = "") -> str:
    """List pages in a wiki.

    Args:
        wiki: wiki name
        category: optional filter (e.g. "concepts", "entities", "sources", "topics", "10-findings")
    """
    adapter = registry.get_adapter(wiki)
    if adapter is None:
        available = ", ".join(registry.wiki_names)
        return f"Wiki '{wiki}' not found. Available: {available}"

    pages = adapter.list_pages()
    if category:
        pages = [p for p in pages if p.category == category]

    if not pages:
        return f"No pages in '{wiki}' under category '{category}'."

    lines = [f"## Pages in {wiki} ({len(pages)} total)\n"]
    current_cat = ""
    for p in pages:
        if p.category != current_cat:
            current_cat = p.category
            if current_cat:
                lines.append(f"\n### {current_cat}")
        tags = f" [{', '.join(p.tags)}]" if p.tags else ""
        status = f" ({p.status})" if p.status else ""
        lines.append(f"- **{p.title}**{tags}{status} → `{p.rel_path}`")

    return "\n".join(lines)


@mcp.tool()
def list_wikis() -> str:
    """Overview of every registered wiki."""
    summaries = registry.get_wiki_summaries()
    lines = ["## Registered wikis\n"]
    for s in summaries:
        lines.append(f"- **{s['display_name']}** ({s['adapter_type']}) — {s['page_count']} pages")
    return "\n".join(lines)


@mcp.tool()
def init_wiki(
    path: str,
    name: str = "",
    display_name: str = "",
    domain: str = "",
    register: bool = True,
) -> str:
    """Scaffold a new wiki using the /wiki-skill layout (raw/ + wiki/ + SCHEMA.md).

    Args:
        path: absolute target directory (e.g. "/Users/me/dev/MyProject/wiki-root")
        name: wiki identifier (defaults to the basename of path)
        display_name: portal display name (defaults to name)
        domain: one-sentence description for SCHEMA.md
        register: also add the wiki to config.yaml (default True)
    """
    target = Path(path).expanduser().resolve()
    try:
        result = scaffolder_init(
            path=target,
            name=name,
            display_name=display_name,
            domain=domain,
            adapter="wiki_skill",
            force=False,
        )
    except FileExistsError as e:
        return f"error: {e}"
    except ValueError as e:
        return f"error: {e}"

    lines = [
        f"✓ wiki scaffolded at: {result.path}",
        f"  name: {result.name}, adapter: {result.adapter}",
        f"  created {len(result.created_files)} files",
    ]

    if register:
        wiki_cfg = WikiConfig(
            name=result.name,
            path=result.path,
            adapter=result.adapter,
            display_name=result.display_name,
        )
        try:
            add_wiki_to_config(wiki_cfg)
            lines.append(f"✓ registered in config.yaml: {wiki_cfg.name} → {wiki_cfg.path}")
            lines.append(
                "  restart the service: launchctl kickstart -k gui/$(id -u)/com.librarian"
            )
        except Exception as e:
            lines.append(f"warning: failed to register — {e}")

    lines.append(f"\nNext: drop your first source into {result.path}/raw/ and ingest it.")
    return "\n".join(lines)


@mcp.tool()
def register_wiki(
    path: str,
    name: str = "",
    display_name: str = "",
    adapter: str = "",
) -> str:
    """Add an existing wiki to config.yaml.

    Args:
        path: absolute path to the wiki root (the directory containing SCHEMA.md, or a wiki/ directory beside it)
        name: wiki identifier (defaults to the parent directory name)
        display_name: portal display name
        adapter: "wiki_skill" or "mkdocs" (auto-detected if empty)
    """
    target = Path(path).expanduser().resolve()
    if not target.exists() or not target.is_dir():
        return f"error: {target} does not exist or is not a directory."

    resolved_name = name
    if not resolved_name:
        resolved_name = target.parent.name if target.name == "wiki" else target.name

    resolved_adapter = adapter or detect_adapter_type(target)
    resolved_display = display_name or resolved_name

    cfg = load_config()
    if any(w.name == resolved_name for w in cfg.wikis):
        return f"error: '{resolved_name}' is already registered."

    wiki_cfg = WikiConfig(
        name=resolved_name,
        path=target,
        adapter=resolved_adapter,
        display_name=resolved_display,
    )
    add_wiki_to_config(wiki_cfg)
    return (
        f"✓ registered: {resolved_name} ({resolved_adapter}) → {target}\n"
        "  restart: launchctl kickstart -k gui/$(id -u)/com.librarian"
    )


@mcp.tool()
def lint_wiki(wiki: str = "") -> str:
    """Static checks: broken links, orphan pages, missing frontmatter.

    Args:
        wiki: limit to one wiki (empty for all)
    """
    # Rebuild state on each call so newly-registered wikis are picked up.
    current_config = load_config()
    current_sources = discover_wikis(current_config)
    current_registry = WikiRegistry(current_sources)

    if wiki and wiki not in current_registry.wiki_names:
        available = ", ".join(current_registry.wiki_names)
        return f"error: wiki '{wiki}' not found. Available: {available}"

    reports = lint_all(current_registry, wiki_filter=wiki)
    return format_report(reports)
