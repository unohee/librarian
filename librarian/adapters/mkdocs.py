"""Adapter for MkDocs-style wikis: mkdocs.yml + numbered-prefix directories."""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath

from librarian.adapters.base import WikiAdapter
from librarian.core.models import NavNode, PageContent, PageInfo


class MkDocsAdapter(WikiAdapter):
    """Numbered-prefix directories, no frontmatter, relative-path links."""

    def list_pages(self) -> list[PageInfo]:
        pages: list[PageInfo] = []
        for md_file in sorted(self.root.rglob("*.md")):
            rel = md_file.relative_to(self.root)
            rel_str = str(rel.with_suffix(""))
            info = self._extract_metadata(md_file, rel_str)
            pages.append(info)
        return pages

    def read_page(self, rel_path: str) -> PageContent | None:
        md_file = self._find_md_file(rel_path)
        if md_file is None:
            return None

        rel = md_file.relative_to(self.root)
        rel_str = str(rel.with_suffix(""))
        text = md_file.read_text(encoding="utf-8")
        info = self._extract_metadata(md_file, rel_str)

        return PageContent(info=info, raw_markdown=text)

    def get_nav_tree(self) -> NavNode:
        root_node = NavNode(
            label=self.source.display_name,
            url=f"/wiki/{self.name}/README",
        )

        section_dirs = sorted(
            [d for d in self.root.iterdir() if d.is_dir() and not d.name.startswith(".")],
            key=lambda d: d.name,
        )

        # Top-level markdown files
        for md_file in sorted(self.root.glob("*.md")):
            rel = md_file.relative_to(self.root)
            rel_str = str(rel.with_suffix(""))
            title = self._quick_title(md_file)
            if not title:
                title = rel_str
            root_node.children.append(NavNode(label=title, url=f"/wiki/{self.name}/{rel_str}"))

        # One node per section directory
        for section_dir in section_dirs:
            section_label = self._section_label(section_dir.name)
            section_node = NavNode(label=section_label)

            for md_file in sorted(section_dir.glob("*.md")):
                rel = md_file.relative_to(self.root)
                rel_str = str(rel.with_suffix(""))
                title = self._quick_title(md_file)
                if not title:
                    title = md_file.stem
                section_node.children.append(
                    NavNode(label=title, url=f"/wiki/{self.name}/{rel_str}")
                )

            if section_node.children:
                root_node.children.append(section_node)

        return root_node

    def resolve_link(self, raw_link: str, current_page_path: str) -> str:
        """Rewrite a relative link into a Librarian URL."""
        link = raw_link.strip()

        if link.startswith("http") or link.startswith("#"):
            return link

        current_dir = str(PurePosixPath(current_page_path).parent)
        resolved = (PurePosixPath(current_dir) / link).as_posix()

        # Collapse "..".
        parts: list[str] = []
        for part in resolved.split("/"):
            if part == "..":
                if parts:
                    parts.pop()
            elif part and part != ".":
                parts.append(part)
        resolved = "/".join(parts)

        if resolved.endswith(".md"):
            resolved = resolved[:-3]

        # Split off an optional anchor.
        anchor = ""
        if "#" in resolved:
            resolved, anchor = resolved.rsplit("#", 1)
            anchor = f"#{anchor}"

        return f"/wiki/{self.name}/{resolved}{anchor}"

    def _extract_metadata(self, md_file: Path, rel_path: str) -> PageInfo:
        """MkDocs files have no frontmatter; fall back to H1 and first blockquote."""
        text = md_file.read_text(encoding="utf-8")
        title = self._quick_title_from_text(text)
        description = self._extract_description(text)

        category = ""
        parts = rel_path.split("/")
        if len(parts) > 1:
            category = parts[0]

        return PageInfo(
            wiki_name=self.name,
            rel_path=rel_path,
            title=title if title else rel_path.split("/")[-1],
            description=description,
            category=category,
        )

    def _quick_title(self, md_file: Path) -> str:
        return self._quick_title_from_text(md_file.read_text(encoding="utf-8"))

    def _quick_title_from_text(self, text: str) -> str:
        """Return the first H1 heading, or empty string."""
        for line in text.split("\n"):
            stripped = line.strip()
            if stripped.startswith("# "):
                return stripped[2:].strip()
        return ""

    def _extract_description(self, text: str) -> str:
        """Extract the description from the first blockquote after the H1."""
        in_desc = False
        desc_lines: list[str] = []
        past_title = False

        for line in text.split("\n"):
            stripped = line.strip()
            if stripped.startswith("# ") and not past_title:
                past_title = True
                continue
            if past_title and not in_desc and not stripped:
                continue
            if past_title and stripped.startswith("> "):
                in_desc = True
                desc_lines.append(stripped[2:].strip())
            elif in_desc:
                break

        return " ".join(desc_lines)

    def _section_label(self, dir_name: str) -> str:
        """Turn a directory name like '00-overview' into 'Overview'."""
        cleaned = re.sub(r"^\d+-", "", dir_name)
        return cleaned.replace("-", " ").title()
