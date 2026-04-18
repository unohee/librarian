"""Config loading and saving."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class WikiConfig:
    """Configuration for a single wiki."""

    name: str
    path: Path
    adapter: str  # "wiki_skill" | "mkdocs" | "plain"
    display_name: str = ""


@dataclass
class AppConfig:
    """Top-level app configuration."""

    scan_root: Path = field(default_factory=lambda: Path.home() / "dev")
    wikis: list[WikiConfig] = field(default_factory=list)
    server_host: str = "127.0.0.1"
    server_port: int = 8000


DEFAULT_CONFIG_PATH = Path(__file__).parent.parent / "config.yaml"


def load_config(path: Path | None = None) -> AppConfig:
    """Load config.yaml, falling back to defaults if it is missing."""
    if path is None:
        path = DEFAULT_CONFIG_PATH

    config = AppConfig()

    if not path.exists():
        return config

    with open(path) as f:
        raw = yaml.safe_load(f) or {}

    if "scan_root" in raw:
        config.scan_root = Path(raw["scan_root"]).expanduser().resolve()

    if "server" in raw:
        srv = raw["server"]
        config.server_host = srv.get("host", config.server_host)
        config.server_port = srv.get("port", config.server_port)

    if "wikis" in raw and isinstance(raw["wikis"], dict):
        for name, wiki_raw in raw["wikis"].items():
            config.wikis.append(
                WikiConfig(
                    name=name,
                    path=Path(wiki_raw["path"]).expanduser().resolve(),
                    adapter=wiki_raw.get("adapter", "plain"),
                    display_name=wiki_raw.get("display_name", name),
                )
            )

    return config


def add_wiki_to_config(
    wiki: WikiConfig,
    config_path: Path | None = None,
) -> None:
    """Insert or update a wiki entry in config.yaml.

    Other fields (scan_root, server, etc.) are preserved best-effort,
    but YAML comments are lost because we round-trip through safe_load.
    """
    if config_path is None:
        config_path = DEFAULT_CONFIG_PATH

    raw: dict = {}
    if config_path.exists():
        with open(config_path) as f:
            raw = yaml.safe_load(f) or {}

    wikis = raw.setdefault("wikis", {})
    if not isinstance(wikis, dict):
        raise ValueError("'wikis' in config.yaml is not a mapping.")

    wikis[wiki.name] = {
        "path": str(wiki.path),
        "adapter": wiki.adapter,
        "display_name": wiki.display_name or wiki.name,
    }

    with open(config_path, "w") as f:
        yaml.safe_dump(raw, f, allow_unicode=True, sort_keys=False, default_flow_style=False)


def remove_wiki_from_config(
    name: str,
    config_path: Path | None = None,
) -> bool:
    """Remove a wiki entry from config.yaml. Returns True if removed."""
    if config_path is None:
        config_path = DEFAULT_CONFIG_PATH

    if not config_path.exists():
        return False

    with open(config_path) as f:
        raw = yaml.safe_load(f) or {}

    wikis = raw.get("wikis", {})
    if name not in wikis:
        return False

    del wikis[name]

    with open(config_path, "w") as f:
        yaml.safe_dump(raw, f, allow_unicode=True, sort_keys=False, default_flow_style=False)
    return True
