"""In-memory TF-IDF full-text search index."""

from __future__ import annotations

import math
import re
from collections import defaultdict
from typing import TYPE_CHECKING

from librarian.core.models import PageInfo, SearchResult

if TYPE_CHECKING:
    from librarian.core.registry import WikiRegistry

# Tokens: ASCII alphanumerics + CJK ranges, split on everything else.
TOKEN_RE = re.compile(r"[a-zA-Z0-9가-힣\uAC00-\uD7AF]+")


def tokenize(text: str) -> list[str]:
    """Return a list of lowercase tokens."""
    return [t.lower() for t in TOKEN_RE.findall(text)]


class SearchIndex:
    """Simple TF-IDF inverted index kept entirely in memory."""

    def __init__(self) -> None:
        # token → {doc_id: tf}
        self._inverted: dict[str, dict[int, float]] = defaultdict(dict)
        self._docs: list[_DocEntry] = []
        self._doc_count = 0

    def build(self, registry: WikiRegistry) -> None:
        """Index every page across every registered wiki."""
        self._inverted.clear()
        self._docs.clear()

        for adapter in registry.get_all_adapters():
            for page_info in adapter.list_pages():
                page = adapter.read_page(page_info.rel_path)
                if page is None:
                    continue

                # Search surface: title + tags + body
                text_parts = [
                    page_info.title,
                    " ".join(page_info.tags),
                    page.raw_markdown,
                ]
                full_text = " ".join(text_parts)
                tokens = tokenize(full_text)

                if not tokens:
                    continue

                doc_id = len(self._docs)
                self._docs.append(_DocEntry(info=page_info, text=full_text))

                # Term frequencies
                tf_counts: dict[str, int] = defaultdict(int)
                for token in tokens:
                    tf_counts[token] += 1

                doc_len = len(tokens)
                for token, count in tf_counts.items():
                    self._inverted[token][doc_id] = count / doc_len

        self._doc_count = len(self._docs)

    def search(
        self,
        query: str,
        wiki_name: str | None = None,
        max_results: int = 30,
    ) -> list[SearchResult]:
        """Run a TF-IDF search. If wiki_name is set, results are scoped to that wiki."""
        query_tokens = tokenize(query)
        if not query_tokens:
            return []

        scores: dict[int, float] = defaultdict(float)

        for token in query_tokens:
            postings = self._inverted.get(token)
            if not postings:
                continue

            df = len(postings)
            idf = math.log((self._doc_count + 1) / (df + 1)) + 1

            for doc_id, tf in postings.items():
                if wiki_name and self._docs[doc_id].info.wiki_name != wiki_name:
                    continue
                scores[doc_id] += tf * idf

        # Boost documents where the query appears in the title
        for doc_id in scores:
            title_tokens = tokenize(self._docs[doc_id].info.title)
            for qt in query_tokens:
                if qt in title_tokens:
                    scores[doc_id] *= 2.0

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:max_results]

        results: list[SearchResult] = []
        for doc_id, score in ranked:
            doc = self._docs[doc_id]
            snippet = self._extract_snippet(doc.text, query_tokens)
            results.append(SearchResult(page=doc.info, score=score, snippet=snippet))

        return results

    def _extract_snippet(self, text: str, query_tokens: list[str], context_chars: int = 150) -> str:
        """Pull a snippet around the first matching token."""
        text_lower = text.lower()
        best_pos = -1
        for token in query_tokens:
            pos = text_lower.find(token)
            if pos >= 0:
                best_pos = pos
                break

        if best_pos < 0:
            return text[:context_chars * 2] + "..."

        start = max(0, best_pos - context_chars)
        end = min(len(text), best_pos + context_chars)
        snippet = text[start:end].strip()

        if start > 0:
            snippet = "..." + snippet
        if end < len(text):
            snippet = snippet + "..."

        return snippet


class _DocEntry:
    __slots__ = ("info", "text")

    def __init__(self, info: PageInfo, text: str) -> None:
        self.info = info
        self.text = text
