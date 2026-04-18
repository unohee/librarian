"""Adapter for the /wiki skill layout: SCHEMA.md + wiki/{entities,concepts,...}."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import frontmatter

from librarian.adapters.base import WikiAdapter
from librarian.core.models import NavNode, PageContent, PageInfo


# Category directories under wiki/
CATEGORIES = ["concepts", "entities", "sources", "topics", "syntheses"]


class WikiSkillAdapter(WikiAdapter):
    """/wiki skill pattern: SCHEMA.md at the root, content under wiki/."""

    def _content_root(self) -> Path:
        """Content lives under wiki/ (falling back to the root if that is missing)."""
        wiki_subdir = self.root / "wiki"
        if wiki_subdir.is_dir():
            return wiki_subdir
        return self.root

    def list_pages(self) -> list[PageInfo]:
        pages: list[PageInfo] = []
        content_root = self._content_root()

        for md_file in sorted(content_root.rglob("*.md")):
            rel = md_file.relative_to(content_root)
            rel_str = str(rel.with_suffix(""))

            info = self._extract_metadata(md_file, rel_str)
            pages.append(info)

        return pages

    def read_page(self, rel_path: str) -> PageContent | None:
        md_file = self._find_md_file(rel_path)
        if md_file is None:
            return None

        content_root = self._content_root()
        rel = md_file.relative_to(content_root)
        rel_str = str(rel.with_suffix(""))

        text = md_file.read_text(encoding="utf-8")
        info = self._extract_metadata(md_file, rel_str)

        post = frontmatter.loads(text)
        body = post.content

        return PageContent(info=info, raw_markdown=body)

    def get_nav_tree(self) -> NavNode:
        root_node = NavNode(label=self.source.display_name, url=f"/wiki/{self.name}/index")
        content_root = self._content_root()

        # SCHEMA.md (lives at the wiki root, outside wiki/).
        schema_path = self.root / "SCHEMA.md"
        if schema_path.exists():
            root_node.children.append(NavNode(label="SCHEMA", url=f"/wiki/{self.name}/_schema"))

        # index.md
        if (content_root / "index.md").exists():
            root_node.children.append(NavNode(label="Index", url=f"/wiki/{self.name}/index"))

        # Category sections
        for cat in CATEGORIES:
            cat_dir = content_root / cat
            if not cat_dir.is_dir():
                continue
            cat_node = NavNode(label=cat.capitalize())
            for md_file in sorted(cat_dir.glob("*.md")):
                rel = md_file.relative_to(content_root)
                rel_str = str(rel.with_suffix(""))
                title = self._quick_title(md_file)
                cat_node.children.append(NavNode(label=title, url=f"/wiki/{self.name}/{rel_str}"))
            if cat_node.children:
                root_node.children.append(cat_node)

        return root_node

    def resolve_link(self, raw_link: str, current_page_path: str) -> str:
        """Convert [[wiki-link]] or a relative path into a Librarian URL."""
        link = raw_link.strip()
        # [[target]] or [[target|display]]
        if link.startswith("[[") and link.endswith("]]"):
            inner = link[2:-2]
            if "|" in inner:
                inner = inner.split("|")[0].strip()
            if "#" in inner:
                inner = inner.split("#")[0].strip()
            if inner.endswith(".md"):
                inner = inner[:-3]
            return f"/wiki/{self.name}/{inner}"

        # Relative path
        if not link.startswith("/") and not link.startswith("http"):
            from pathlib import PurePosixPath

            current_dir = str(PurePosixPath(current_page_path).parent)
            resolved = str((PurePosixPath(current_dir) / link).as_posix())
            if resolved.endswith(".md"):
                resolved = resolved[:-3]
            parts = []
            for part in resolved.split("/"):
                if part == "..":
                    if parts:
                        parts.pop()
                elif part and part != ".":
                    parts.append(part)
            resolved = "/".join(parts)
            return f"/wiki/{self.name}/{resolved}"

        return raw_link

    def _extract_metadata(self, md_file: Path, rel_path: str) -> PageInfo:
        """Pull title/tags/status/updated from frontmatter (falling back to H1)."""
        text = md_file.read_text(encoding="utf-8")
        post = frontmatter.loads(text)

        title = post.get("title", "")
        if not title:
            title = self._quick_title_from_text(text)

        tags = post.get("tags", [])
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",")]

        status = post.get("status", "")
        updated = post.get("updated")
        if isinstance(updated, str):
            try:
                updated = date.fromisoformat(updated)
            except ValueError:
                updated = None

        category = ""
        parts = rel_path.split("/")
        if len(parts) > 1 and parts[0] in CATEGORIES:
            category = parts[0]

        return PageInfo(
            wiki_name=self.name,
            rel_path=rel_path,
            title=title,
            tags=tags,
            status=status,
            updated=updated,
            category=category,
        )

    def _quick_title(self, md_file: Path) -> str:
        """Fast title extraction: read the file and grab the first H1."""
        return self._quick_title_from_text(md_file.read_text(encoding="utf-8"))

    def _quick_title_from_text(self, text: str) -> str:
        """Return the first H1 heading, or an empty string."""
        for line in text.split("\n"):
            line = line.strip()
            if line.startswith("# "):
                return line[2:].strip()
        return ""

    def read_schema(self) -> str | None:
        """Return the content of SCHEMA.md if it exists."""
        schema_path = self.root / "SCHEMA.md"
        if schema_path.exists():
            return schema_path.read_text(encoding="utf-8")
        return None
