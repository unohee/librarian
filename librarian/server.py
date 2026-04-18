"""FastAPI app — routes and startup."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from librarian.config import load_config
from librarian.core.discovery import discover_wikis
from librarian.core.models import PageContent
from librarian.core.registry import WikiRegistry
from librarian.core.renderer import render_page
from librarian.core.search import SearchIndex

BASE_DIR = Path(__file__).parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="Librarian", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

templates = Jinja2Templates(directory=TEMPLATES_DIR)

# Populated in the startup handler.
registry: WikiRegistry | None = None
search_index: SearchIndex | None = None


@app.on_event("startup")
async def startup() -> None:
    global registry, search_index
    config = load_config()
    sources = discover_wikis(config)
    registry = WikiRegistry(sources)
    search_index = SearchIndex()
    search_index.build(registry)


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request) -> HTMLResponse:
    """Dashboard — overview of every registered wiki."""
    assert registry is not None
    summaries = registry.get_wiki_summaries()
    nav_trees = registry.get_nav_trees()
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        context={
            "summaries": summaries,
            "nav_trees": nav_trees,
            "current_wiki": None,
        },
    )


@app.get("/wiki/{wiki_name}/", response_class=HTMLResponse)
async def wiki_landing(request: Request, wiki_name: str) -> HTMLResponse:
    """Wiki landing page — index.md or README.md."""
    assert registry is not None
    adapter = registry.get_adapter(wiki_name)
    if adapter is None:
        return HTMLResponse("<h1>Wiki not found</h1>", status_code=404)

    page: PageContent | None = None
    for candidate in ["index", "README"]:
        page = adapter.read_page(candidate)
        if page is not None:
            break

    if page is None:
        # Fall back to the first available page.
        pages = adapter.list_pages()
        if pages:
            return RedirectResponse(url=pages[0].url)
        return HTMLResponse("<h1>No pages</h1>", status_code=404)

    page = render_page(page, adapter)
    nav_trees = registry.get_nav_trees()

    return templates.TemplateResponse(
        request,
        "page.html",
        context={
            "page": page,
            "nav_trees": nav_trees,
            "current_wiki": wiki_name,
        },
    )


@app.get("/wiki/{wiki_name}/{path:path}", response_class=HTMLResponse)
async def wiki_page(request: Request, wiki_name: str, path: str) -> HTMLResponse:
    """A single wiki page."""
    assert registry is not None
    adapter = registry.get_adapter(wiki_name)
    if adapter is None:
        return HTMLResponse("<h1>Wiki not found</h1>", status_code=404)

    # Special path: _schema exposes SCHEMA.md for wiki_skill adapters.
    if path == "_schema":
        from librarian.adapters.wiki_skill import WikiSkillAdapter

        if isinstance(adapter, WikiSkillAdapter):
            schema_text = adapter.read_schema()
            if schema_text:
                from librarian.core.models import PageInfo

                page = PageContent(
                    info=PageInfo(
                        wiki_name=wiki_name,
                        rel_path="_schema",
                        title=f"{wiki_name} Schema",
                    ),
                    raw_markdown=schema_text,
                )
                page = render_page(page, adapter)
                nav_trees = registry.get_nav_trees()
                return templates.TemplateResponse(
                    request,
                    "page.html",
                    context={
                        "page": page,
                        "nav_trees": nav_trees,
                        "current_wiki": wiki_name,
                    },
                )

    page = adapter.read_page(path)
    if page is None:
        return HTMLResponse(f"<h1>Page not found: {path}</h1>", status_code=404)

    page = render_page(page, adapter)
    nav_trees = registry.get_nav_trees()

    return templates.TemplateResponse(
        request,
        "page.html",
        context={
            "page": page,
            "nav_trees": nav_trees,
            "current_wiki": wiki_name,
        },
    )


@app.get("/search", response_class=HTMLResponse)
async def search(request: Request, q: str = "", wiki: str = "") -> HTMLResponse:
    """Unified search."""
    assert registry is not None
    assert search_index is not None

    results = []
    if q:
        results = search_index.search(q, wiki_name=wiki if wiki else None)

    nav_trees = registry.get_nav_trees()
    return templates.TemplateResponse(
        request,
        "search.html",
        context={
            "query": q,
            "wiki_filter": wiki,
            "results": results,
            "nav_trees": nav_trees,
            "current_wiki": None,
            "wiki_names": registry.wiki_names,
        },
    )
