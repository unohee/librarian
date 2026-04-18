"""Core data models."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path


@dataclass
class WikiSource:
    """A discovered wiki source."""

    name: str  # identifier used in the config
    root: Path  # absolute path to the wiki root
    adapter_type: str  # "wiki_skill" | "mkdocs" | "plain"
    display_name: str = ""
    description: str = ""

    def __post_init__(self) -> None:
        if not self.display_name:
            self.display_name = self.name


@dataclass
class PageInfo:
    """Page metadata (without content)."""

    wiki_name: str
    rel_path: str  # relative to the wiki root, extension stripped
    title: str
    description: str = ""
    tags: list[str] = field(default_factory=list)
    status: str = ""  # active, draft, stale
    updated: date | None = None
    category: str = ""  # one of concepts / entities / sources / topics / syntheses, or a section name

    @property
    def url(self) -> str:
        return f"/wiki/{self.wiki_name}/{self.rel_path}"


@dataclass
class PageContent:
    """A rendered wiki page."""

    info: PageInfo
    raw_markdown: str
    html: str = ""
    toc_html: str = ""


@dataclass
class NavNode:
    """Navigation tree node."""

    label: str
    url: str = ""
    children: list[NavNode] = field(default_factory=list)
    is_active: bool = False

    @property
    def is_leaf(self) -> bool:
        return len(self.children) == 0


@dataclass
class SearchResult:
    """A single search result entry."""

    page: PageInfo
    score: float
    snippet: str = ""
