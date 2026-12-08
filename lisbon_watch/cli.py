"""Command-line entry for the rental watcher."""
from __future__ import annotations

import argparse
import os
import sys

from .config import load_settings, resolve_config_path
from .engine import RunOptions, execute, format_fatal


def build_parser():
    prog = "python -m lisbon_watch" if sys.argv[0].endswith("__main__.py") else None
    parser = argparse.ArgumentParser(
        prog=prog,
        description=(
            "Multi-site rental watcher (Imovirtual, Casa Sapo, OLX, Idealista via the gander package). "
            "Reads watch.config.yaml. Public search pages only: no login, no messages."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  python watch.py --help\n"
            "  python watch.py --dry --sources imovirtual --areas alcantara\n"
            "  ./run.sh\n"
            "  ./run.sh --all\n"
            "\n"
            "Setup: cp watch.config.example.yaml watch.config.yaml\n"
            "See lisbon_watch/README.md for config keys and environment variables."
        ),
    )
    parser.add_argument(
        "--config", default="",
        help="path to config YAML (default: watch.config.yaml, or WATCH_CONFIG)",
    )
    parser.add_argument(
        "--sources", default=os.environ.get("WATCH_SOURCES", ""),
        help="comma-separated sources (default: sources.enabled). Also WATCH_SOURCES",
    )
    parser.add_argument(
        "--areas", default=os.environ.get("WATCH_AREAS", ""),
        help="comma-separated area slugs (default: areas.include, or every built-in parish). Also WATCH_AREAS",
    )
    parser.add_argument("--all", action="store_true", help="print all current matches, not only new ones")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    parser.add_argument("--dry", action="store_true", help="do not update seen.json, latest.json, or the report file")
    parser.add_argument("--no-verify", action="store_true", help="do not re-check each listing URL")
    return parser


def run(args):
    settings = load_settings(resolve_config_path(args.config), display_name=args.config)
    options = RunOptions(
        sources=args.sources,
        no_verify=args.no_verify,
        show_all=args.all,
        as_json=args.json,
        dry=args.dry,
        areas=args.areas,
    )
    return execute(settings, options)


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return run(args)
    except SystemExit:
        raise
    except Exception:
        print(format_fatal())
        return 1
