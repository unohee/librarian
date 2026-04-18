"""WikiRegistry — owns all wiki sources and dispatches to the right adapter."""

from __future__ import annotations

from librarian.adapters.base import WikiAdapter
from librarian.adapters.mkdocs import MkDocsAdapter
from librarian.adapters.wiki_skill import WikiSkillAdapter
from librarian.core.models import NavNode, PageContent, PageInfo, WikiSource

ADAPTER_MAP: dict[str, type[WikiAdapter]] = {
    "wiki_skill": WikiSkillAdapter,
    "mkdocs": MkDocsAdapter,
}


class WikiRegistry:
    """Holds all discovered wikis and dispatches lookups to adapters."""

    def __init__(self, sources: list[WikiSource]) -> None:
        self._adapters: dict[str, WikiAdapter] = {}
        for source in sources:
            adapter_cls = ADAPTER_MAP.get(source.adapter_type)
            if adapter_cls is None:
                # "plain" or unknown → fall back to MkDocs (most forgiving)
                adapter_cls = MkDocsAdapter
            self._adapters[source.name] = adapter_cls(source)

    @property
    def wiki_names(self) -> list[str]:
        return list(self._adapters.keys())

    def get_adapter(self, wiki_name: str) -> WikiAdapter | None:
        return self._adapters.get(wiki_name)

    def get_all_adapters(self) -> list[WikiAdapter]:
        return list(self._adapters.values())

    def get_page(self, wiki_name: str, rel_path: str) -> PageContent | None:
        adapter = self.get_adapter(wiki_name)
        if adapter is None:
            return None
        return adapter.read_page(rel_path)

    def get_nav_trees(self) -> dict[str, NavNode]:
        """Navigation tree per wiki."""
        return {name: adapter.get_nav_tree() for name, adapter in self._adapters.items()}

    def list_all_pages(self) -> list[PageInfo]:
        """Flattened list of pages across all wikis."""
        pages: list[PageInfo] = []
        for adapter in self._adapters.values():
            pages.extend(adapter.list_pages())
        return pages

    def get_wiki_summaries(self) -> list[dict]:
        """Summary info used by the dashboard view."""
        summaries = []
        for name, adapter in self._adapters.items():
            pages = adapter.list_pages()
            summaries.append({
                "name": name,
                "display_name": adapter.source.display_name,
                "adapter_type": adapter.source.adapter_type,
                "page_count": len(pages),
                "url": f"/wiki/{name}/",
            })
        return summaries
