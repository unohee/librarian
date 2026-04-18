"""Markdown → HTML rendering with link rewriting."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import markdown
from markdown.extensions.toc import TocExtension

if TYPE_CHECKING:
    from librarian.adapters.base import WikiAdapter
    from librarian.core.models import PageContent


# [[wiki-link]] or [[wiki-link|display text]]
WIKI_LINK_RE = re.compile(r"\[\[([^\]]+)\]\]")

# [text](target) — we only rewrite relative, non-anchor links
MD_LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)]+)\)")


def render_page(
    page: PageContent,
    adapter: WikiAdapter,
) -> PageContent:
    """Convert markdown to HTML and rewrite internal links."""
    body = page.raw_markdown
    current_path = page.info.rel_path

    # 1) [[wiki-link]] → [display](/wiki/NAME/target)
    body = _rewrite_wiki_links(body, adapter, current_path)

    # 2) Relative markdown links → absolute Librarian URLs
    body = _rewrite_md_links(body, adapter, current_path)

    # 3) Markdown → HTML
    md = markdown.Markdown(
        extensions=[
            "tables",
            "fenced_code",
            "codehilite",
            "admonition",
            "footnotes",
            "attr_list",
            "def_list",
            "md_in_html",
            TocExtension(permalink=True, toc_depth="2-4"),
        ],
        extension_configs={
            "codehilite": {"css_class": "highlight", "guess_lang": False},
        },
    )

    page.html = md.convert(body)
    page.toc_html = getattr(md, "toc", "")

    return page


def _rewrite_wiki_links(
    text: str,
    adapter: WikiAdapter,
    current_path: str,
) -> str:
    """Turn [[wiki-link]] into a regular markdown link."""

    def replace(m: re.Match) -> str:
        inner = m.group(1)
        display = inner
        target = inner

        if "|" in inner:
            target, display = inner.split("|", 1)
            target = target.strip()
            display = display.strip()

        url = adapter.resolve_link(f"[[{target}]]", current_path)
        return f"[{display}]({url})"

    return WIKI_LINK_RE.sub(replace, text)


def _rewrite_md_links(
    text: str,
    adapter: WikiAdapter,
    current_path: str,
) -> str:
    """Rewrite [text](relative-path) links to Librarian URLs."""

    def replace(m: re.Match) -> str:
        display = m.group(1)
        href = m.group(2)

        # Leave external URLs, anchors, and mailto alone
        if href.startswith("http") or href.startswith("#") or href.startswith("mailto:"):
            return m.group(0)

        url = adapter.resolve_link(href, current_path)
        return f"[{display}]({url})"

    return MD_LINK_RE.sub(replace, text)
