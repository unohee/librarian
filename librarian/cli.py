"""Librarian CLI — init / register / lint subcommands."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from librarian.config import (
    DEFAULT_CONFIG_PATH,
    WikiConfig,
    add_wiki_to_config,
    load_config,
    remove_wiki_from_config,
)
from librarian.core.discovery import detect_adapter_type, discover_wikis
from librarian.core.linter import format_report, lint_all
from librarian.core.registry import WikiRegistry
from librarian.core.scaffolder import init_wiki


def cmd_init(args: argparse.Namespace) -> int:
    """`librarian init <path>` implementation."""
    path = Path(args.path).expanduser().resolve()

    try:
        result = init_wiki(
            path=path,
            name=args.name,
            display_name=args.display_name,
            domain=args.domain,
            adapter=args.adapter,
            force=args.force,
        )
    except FileExistsError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    print(f"✓ wiki scaffolded at: {result.path}")
    print(f"  name: {result.name}")
    print(f"  adapter: {result.adapter}")
    print(f"  created {len(result.created_files)} files:")
    for f in result.created_files:
        try:
            rel = f.relative_to(result.path)
            print(f"    - {rel}")
        except ValueError:
            print(f"    - {f}")

    # Auto-register unless the user opted out.
    # WikiSkillAdapter expects SCHEMA.md at the root with wiki/ beneath it,
    # so we register the root itself (not the wiki/ subdirectory).
    if args.register:
        wiki_cfg = WikiConfig(
            name=result.name,
            path=result.path,
            adapter=result.adapter,
            display_name=result.display_name,
        )
        try:
            add_wiki_to_config(wiki_cfg, config_path=args.config)
            print(f"✓ registered in config.yaml: {wiki_cfg.name} → {wiki_cfg.path}")
            print("  restart the service to pick up the change:")
            print("    launchctl kickstart -k gui/$(id -u)/com.librarian")
        except Exception as e:
            print(f"warning: failed to register — {e}", file=sys.stderr)

    print(f"\nNext: drop your first source into {result.path}/raw/ and ingest it.")
    return 0


def cmd_register(args: argparse.Namespace) -> int:
    """`librarian register <path>` implementation."""
    if args.remove:
        if remove_wiki_from_config(args.remove, config_path=args.config):
            print(f"✓ removed: {args.remove}")
            return 0
        print(f"error: '{args.remove}' is not registered.", file=sys.stderr)
        return 1

    if not args.path:
        print("error: provide <path>, or use --remove <name>.", file=sys.stderr)
        return 1

    path = Path(args.path).expanduser().resolve()
    if not path.exists() or not path.is_dir():
        print(f"error: {path} does not exist or is not a directory.", file=sys.stderr)
        return 1

    name = args.name or path.parent.name if path.name == "wiki" else args.name or path.name
    adapter = args.adapter or detect_adapter_type(path)
    display_name = args.display_name or name

    existing = load_config(args.config)
    if any(w.name == name for w in existing.wikis):
        print(
            f"error: '{name}' is already registered. Use a different --name or remove it first.",
            file=sys.stderr,
        )
        return 1

    wiki_cfg = WikiConfig(name=name, path=path, adapter=adapter, display_name=display_name)
    add_wiki_to_config(wiki_cfg, config_path=args.config)
    print(f"✓ registered: {name} ({adapter}) → {path}")
    print("  launchctl kickstart -k gui/$(id -u)/com.librarian")
    return 0


def cmd_lint(args: argparse.Namespace) -> int:
    """`librarian lint [--wiki <name>]` implementation."""
    config = load_config(args.config)
    sources = discover_wikis(config)
    registry = WikiRegistry(sources)

    if args.wiki and args.wiki not in registry.wiki_names:
        print(
            f"error: wiki '{args.wiki}' not found. Available: {', '.join(registry.wiki_names)}",
            file=sys.stderr,
        )
        return 1

    reports = lint_all(registry, wiki_filter=args.wiki or "")
    print(format_report(reports))

    # Non-zero exit if any errors surfaced.
    total_errors = sum(r.error_count for r in reports)
    return 1 if total_errors > 0 else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="librarian",
        description="Librarian — local wiki portal CLI",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help=f"path to config.yaml (default: {DEFAULT_CONFIG_PATH})",
    )

    sub = parser.add_subparsers(dest="cmd", required=True)

    # init
    p_init = sub.add_parser("init", help="scaffold a new wiki")
    p_init.add_argument("path", help="directory to create the wiki in")
    p_init.add_argument("--name", default="", help="wiki identifier (default: basename of path)")
    p_init.add_argument("--display-name", default="", help="name shown in the portal")
    p_init.add_argument("--domain", default="", help="domain description injected into SCHEMA.md")
    p_init.add_argument(
        "--adapter",
        default="wiki_skill",
        choices=["wiki_skill"],
        help="adapter type",
    )
    p_init.add_argument(
        "--register",
        dest="register",
        action="store_true",
        default=True,
        help="auto-register in config.yaml (default)",
    )
    p_init.add_argument(
        "--no-register",
        dest="register",
        action="store_false",
        help="skip registration",
    )
    p_init.add_argument(
        "--force",
        action="store_true",
        help="write into an existing non-empty directory",
    )
    p_init.set_defaults(func=cmd_init)

    # register
    p_reg = sub.add_parser("register", help="register an existing wiki in config.yaml")
    p_reg.add_argument("path", nargs="?", default="", help="wiki directory")
    p_reg.add_argument("--name", default="", help="wiki identifier (default: inferred from path)")
    p_reg.add_argument("--display-name", default="", help="name shown in the portal")
    p_reg.add_argument(
        "--adapter",
        default="",
        help="adapter type (default: auto-detect)",
    )
    p_reg.add_argument("--remove", default="", help="unregister the wiki with this name")
    p_reg.set_defaults(func=cmd_register)

    # lint
    p_lint = sub.add_parser("lint", help="static wiki checks (broken links, orphans, ...)")
    p_lint.add_argument("--wiki", default="", help="limit to a single wiki (default: all)")
    p_lint.set_defaults(func=cmd_lint)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
