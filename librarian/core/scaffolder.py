"""Scaffold new wiki directories from templates."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

# Template root lives next to this package.
_TEMPLATE_ROOT = Path(__file__).parent.parent / "templates"

# Category subdirectories used by the wiki_skill adapter.
_WIKI_SKILL_CATEGORIES = ["entities", "concepts", "sources", "topics", "syntheses"]
_RAW_CATEGORIES = ["articles", "papers", "notes", "assets"]


@dataclass
class ScaffoldResult:
    """Summary of what was scaffolded."""

    path: Path
    name: str
    display_name: str
    adapter: str
    created_files: list[Path]


def init_wiki(
    path: Path,
    name: str = "",
    display_name: str = "",
    domain: str = "",
    adapter: str = "wiki_skill",
    force: bool = False,
) -> ScaffoldResult:
    """Scaffold a fresh wiki directory.

    Args:
        path: Absolute path of the wiki to create.
        name: Internal identifier (used as config key). Defaults to path.name.
        display_name: Human-readable name in the portal. Defaults to ``name``.
        domain: One-sentence description injected into SCHEMA.md.
        adapter: Only "wiki_skill" is fully supported for now.
        force: If True, write into an existing directory (may overwrite).

    Returns:
        ScaffoldResult with the list of created files.

    Raises:
        FileExistsError: ``path`` already exists and is non-empty, ``force=False``.
        ValueError: unsupported adapter.
    """
    if adapter != "wiki_skill":
        raise ValueError(
            f"Adapter '{adapter}' is not supported yet; only 'wiki_skill' is available."
        )

    path = Path(path).expanduser().resolve()

    if path.exists() and not force and any(path.iterdir()):
        raise FileExistsError(
            f"{path} already exists and is not empty. Use --force to overwrite or choose another path."
        )

    name = name or path.name
    display_name = display_name or name
    domain = domain or f"{display_name} project knowledge base."
    created_date = date.today().isoformat()

    path.mkdir(parents=True, exist_ok=True)
    wiki_dir = path / "wiki"
    wiki_dir.mkdir(exist_ok=True)
    raw_dir = path / "raw"
    raw_dir.mkdir(exist_ok=True)

    created: list[Path] = []

    for cat in _WIKI_SKILL_CATEGORIES:
        cat_dir = wiki_dir / cat
        cat_dir.mkdir(exist_ok=True)
        gitkeep = cat_dir / ".gitkeep"
        if not gitkeep.exists():
            gitkeep.write_text("")
            created.append(gitkeep)

    for cat in _RAW_CATEGORIES:
        cat_dir = raw_dir / cat
        cat_dir.mkdir(exist_ok=True)
        gitkeep = cat_dir / ".gitkeep"
        if not gitkeep.exists():
            gitkeep.write_text("")
            created.append(gitkeep)

    env = Environment(
        loader=FileSystemLoader(str(_TEMPLATE_ROOT / adapter)),
        autoescape=select_autoescape(enabled_extensions=()),
        keep_trailing_newline=True,
    )

    template_ctx = {
        "name": name,
        "display_name": display_name,
        "domain": domain,
        "created_date": created_date,
        "adapter": adapter,
    }

    schema_path = path / "SCHEMA.md"
    if not schema_path.exists() or force:
        schema_path.write_text(env.get_template("SCHEMA.md.j2").render(**template_ctx))
        created.append(schema_path)

    index_path = wiki_dir / "index.md"
    if not index_path.exists() or force:
        index_path.write_text(env.get_template("index.md.j2").render(**template_ctx))
        created.append(index_path)

    log_path = wiki_dir / "log.md"
    if not log_path.exists() or force:
        log_path.write_text(env.get_template("log.md.j2").render(**template_ctx))
        created.append(log_path)

    return ScaffoldResult(
        path=path,
        name=name,
        display_name=display_name,
        adapter=adapter,
        created_files=created,
    )
