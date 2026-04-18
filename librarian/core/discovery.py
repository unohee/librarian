"""Auto-discovery of wiki directories under scan_root."""

from __future__ import annotations

from pathlib import Path

from librarian.config import AppConfig
from librarian.core.models import WikiSource


def detect_adapter_type(wiki_path: Path) -> str:
    """Infer the adapter type for a given wiki root.

    wiki_path is the root that will be registered. WikiSkill expects
    SCHEMA.md + a wiki/ subdirectory at this root, but users sometimes
    pass the wiki/ subdirectory directly, so we also check the parent.
    """
    # SCHEMA.md + wiki/ subdirectory → /wiki skill layout
    if (wiki_path / "SCHEMA.md").exists() and (wiki_path / "wiki").is_dir():
        return "wiki_skill"

    # User passed the wiki/ subdir directly: category dirs here + SCHEMA.md in parent
    has_categories = any((wiki_path / c).is_dir() for c in ("concepts", "entities", "sources"))
    if has_categories and (wiki_path.parent / "SCHEMA.md").exists():
        return "wiki_skill"

    # mkdocs.yml in a parent directory → MkDocs layout
    for parent in [wiki_path.parent, wiki_path.parent.parent]:
        if (parent / "mkdocs.yml").exists():
            return "mkdocs"

    return "plain"


def discover_wikis(config: AppConfig) -> list[WikiSource]:
    """Build the list of wiki sources. Explicit config entries take precedence."""
    sources: list[WikiSource] = []
    seen_paths: set[Path] = set()

    # 1) Wikis explicitly declared in config.yaml
    for wc in config.wikis:
        if wc.path.exists():
            sources.append(
                WikiSource(
                    name=wc.name,
                    root=wc.path,
                    adapter_type=wc.adapter,
                    display_name=wc.display_name,
                )
            )
            seen_paths.add(wc.path.resolve())

    # 2) Auto-scan for wiki/ directories under scan_root
    scan_root = config.scan_root
    if scan_root.exists():
        for candidate in _scan_wiki_dirs(scan_root):
            resolved = candidate.resolve()
            if resolved in seen_paths:
                continue
            # Skip librarian's own directory
            if "librarian" in resolved.parts:
                continue
            adapter_type = detect_adapter_type(candidate)
            name = _derive_name(candidate, scan_root)
            sources.append(
                WikiSource(
                    name=name,
                    root=candidate,
                    adapter_type=adapter_type,
                )
            )
            seen_paths.add(resolved)

    return sources


def _scan_wiki_dirs(scan_root: Path) -> list[Path]:
    """Find wiki directories up to 3 levels deep under scan_root."""
    results: list[Path] = []
    for depth_pattern in ["*/wiki", "*/docs/wiki"]:
        for candidate in scan_root.glob(depth_pattern):
            if candidate.is_dir() and _has_markdown(candidate):
                results.append(candidate)
    return results


def _has_markdown(directory: Path) -> bool:
    """True if the directory contains at least one .md file."""
    return any(directory.rglob("*.md"))


def _derive_name(wiki_path: Path, scan_root: Path) -> str:
    """Derive a project name from the wiki path relative to scan_root."""
    try:
        rel = wiki_path.relative_to(scan_root)
        return rel.parts[0]
    except (ValueError, IndexError):
        return wiki_path.parent.name
