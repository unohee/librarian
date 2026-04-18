"""Abstract wiki adapter interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from librarian.core.models import NavNode, PageContent, PageInfo, WikiSource


class WikiAdapter(ABC):
    """Common interface implemented by each wiki-format adapter."""

    def __init__(self, source: WikiSource) -> None:
        self.source = source
        self.name = source.name
        self.root = source.root

    @abstractmethod
    def list_pages(self) -> list[PageInfo]:
        """Metadata for every page in this wiki."""

    @abstractmethod
    def read_page(self, rel_path: str) -> PageContent | None:
        """Load a page by its relative path. Returns None if missing."""

    @abstractmethod
    def get_nav_tree(self) -> NavNode:
        """Build the sidebar navigation tree."""

    @abstractmethod
    def resolve_link(self, raw_link: str, current_page_path: str) -> str:
        """Convert an in-wiki link target into a Librarian URL."""

    def _find_md_file(self, rel_path: str) -> Path | None:
        """Locate a .md file by relative path, trying common variants."""
        content_root = self._content_root()
        candidate = content_root / rel_path
        if candidate.exists() and candidate.is_file():
            return candidate
        candidate_md = content_root / f"{rel_path}.md"
        if candidate_md.exists():
            return candidate_md
        readme = content_root / rel_path / "README.md"
        if readme.exists():
            return readme
        return None

    def _content_root(self) -> Path:
        """Directory that holds the actual markdown content."""
        return self.root
