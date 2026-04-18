"""Static wiki lint — checks that run without any LLM."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import frontmatter

if TYPE_CHECKING:
    from librarian.adapters.base import WikiAdapter
    from librarian.core.registry import WikiRegistry

WIKI_LINK_RE = re.compile(r"\[\[([^\]]+)\]\]")
MD_LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)]+)\)")


@dataclass
class LintIssue:
    """A single lint issue."""

    wiki: str
    page: str  # page rel_path
    severity: str  # "error" | "warning" | "info"
    category: str  # "broken_link" | "orphan" | "missing_frontmatter"
    message: str


@dataclass
class LintReport:
    """Per-wiki lint summary."""

    wiki: str
    page_count: int
    issues: list[LintIssue] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "error")

    @property
    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == "warning")


def lint_wiki(adapter: WikiAdapter) -> LintReport:
    """Run the static checks on a single wiki."""
    wiki_name = adapter.source.name
    pages = adapter.list_pages()
    report = LintReport(wiki=wiki_name, page_count=len(pages))

    page_paths = {p.rel_path for p in pages}

    # Track which pages are referenced by others (for orphan detection).
    referenced: set[str] = set()

    for page_info in pages:
        page_content = adapter.read_page(page_info.rel_path)
        if page_content is None:
            continue

        body = page_content.raw_markdown

        # 1) Broken wiki-links
        for m in WIKI_LINK_RE.finditer(body):
            target = m.group(1).split("|")[0].split("#")[0].strip()
            if target.endswith(".md"):
                target = target[:-3]
            referenced.add(target)

            if target not in page_paths and not _looks_like_external(target):
                report.issues.append(
                    LintIssue(
                        wiki=wiki_name,
                        page=page_info.rel_path,
                        severity="warning",
                        category="broken_link",
                        message=f"wiki-link [[{target}]] does not resolve to a known page.",
                    )
                )

        # 2) Broken relative markdown links (only the ones that look like page refs)
        for m in MD_LINK_RE.finditer(body):
            href = m.group(2).strip()
            if href.startswith("http") or href.startswith("#") or href.startswith("mailto:"):
                continue
            if not href.endswith(".md"):
                continue

            resolved = _resolve_relative(page_info.rel_path, href)
            if resolved is None:
                continue
            referenced.add(resolved)

            if resolved not in page_paths:
                report.issues.append(
                    LintIssue(
                        wiki=wiki_name,
                        page=page_info.rel_path,
                        severity="warning",
                        category="broken_link",
                        message=f"Relative link '{href}' does not resolve (→ {resolved}).",
                    )
                )

        # 3) Required frontmatter fields (wiki_skill adapter only)
        if adapter.source.adapter_type == "wiki_skill":
            _check_frontmatter(page_info.rel_path, body, wiki_name, report)

    # 4) Orphan pages (root pages are excluded).
    for page_info in pages:
        rel = page_info.rel_path
        if _is_root_page(rel):
            continue
        if rel not in referenced:
            report.issues.append(
                LintIssue(
                    wiki=wiki_name,
                    page=rel,
                    severity="info",
                    category="orphan",
                    message="No other page references this page (orphan).",
                )
            )

    return report


def lint_all(registry: WikiRegistry, wiki_filter: str = "") -> list[LintReport]:
    """Lint every wiki, or just one if wiki_filter is set."""
    reports: list[LintReport] = []
    for adapter in registry.get_all_adapters():
        if wiki_filter and adapter.source.name != wiki_filter:
            continue
        reports.append(lint_wiki(adapter))
    return reports


def format_report(reports: list[LintReport]) -> str:
    """Human-readable lint report."""
    if not reports:
        return "No wikis to lint."

    lines: list[str] = []
    total_errors = 0
    total_warnings = 0
    total_infos = 0

    for r in reports:
        info_count = sum(1 for i in r.issues if i.severity == "info")
        total_errors += r.error_count
        total_warnings += r.warning_count
        total_infos += info_count

        lines.append(f"## {r.wiki} ({r.page_count} pages)")
        lines.append(
            f"  errors: {r.error_count}, warnings: {r.warning_count}, infos: {info_count}"
        )

        if not r.issues:
            lines.append("  ✓ clean")
            lines.append("")
            continue

        by_cat: dict[str, list[LintIssue]] = {}
        for issue in r.issues:
            by_cat.setdefault(issue.category, []).append(issue)

        for cat, issues in by_cat.items():
            lines.append(f"\n  ### {cat} ({len(issues)})")
            for issue in issues[:20]:
                lines.append(f"    [{issue.severity}] {issue.page}: {issue.message}")
            if len(issues) > 20:
                lines.append(f"    ... ({len(issues) - 20} more)")
        lines.append("")

    lines.append(
        f"=== totals: errors={total_errors}, warnings={total_warnings}, infos={total_infos}"
    )
    return "\n".join(lines)


# === Helpers ===


def _looks_like_external(target: str) -> bool:
    """Rough check for external or special targets we should not validate."""
    return target.startswith(("http", "/", "_", "mailto:"))


def _resolve_relative(current: str, href: str) -> str | None:
    """Resolve a relative href against the current page path, stripping .md."""
    from pathlib import PurePosixPath

    if href.endswith(".md"):
        href = href[:-3]

    current_dir = str(PurePosixPath(current).parent)
    resolved = (PurePosixPath(current_dir) / href).as_posix()

    parts: list[str] = []
    for part in resolved.split("/"):
        if part == "..":
            if parts:
                parts.pop()
        elif part and part != ".":
            parts.append(part)
    return "/".join(parts) if parts else None


def _is_root_page(rel: str) -> bool:
    """Pages like index / README / log / schema are exempt from orphan checks."""
    name = rel.rsplit("/", 1)[-1].lower()
    return name in ("index", "readme", "log", "schema")


def _check_frontmatter(
    rel_path: str,
    body: str,
    wiki_name: str,
    report: LintReport,
) -> None:
    """Check for required frontmatter fields on wiki_skill pages."""
    if not body.lstrip().startswith("---"):
        if _is_root_page(rel_path):
            return
        report.issues.append(
            LintIssue(
                wiki=wiki_name,
                page=rel_path,
                severity="info",
                category="missing_frontmatter",
                message="No YAML frontmatter.",
            )
        )
        return

    try:
        post = frontmatter.loads(body)
    except Exception as e:
        report.issues.append(
            LintIssue(
                wiki=wiki_name,
                page=rel_path,
                severity="warning",
                category="missing_frontmatter",
                message=f"Failed to parse frontmatter: {e}",
            )
        )
        return

    if not post.get("title"):
        report.issues.append(
            LintIssue(
                wiki=wiki_name,
                page=rel_path,
                severity="info",
                category="missing_frontmatter",
                message="frontmatter is missing 'title'.",
            )
        )
