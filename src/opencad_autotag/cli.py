import argparse
from pathlib import Path

from . import __version__
from .config import default_config, load_config, save_config


def main():
    parser = argparse.ArgumentParser(description="Open CAD Studio symbol auto-numbering")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--config", type=Path, default=default_config(), help="Rules JSON file")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="Create an empty configuration, without replacing existing rules")
    sub.add_parser("run", help="Observe local OpenCAD GUI sessions (Windows)")
    sub.add_parser("manage", help="Open the Chinese prefix/pause management window")
    sub.add_parser("pause", help="Pause automatic numbering")
    sub.add_parser("resume", help="Resume numbering (run must also be active)")
    prepare = sub.add_parser("prepare-library", help="Prepare DXF copies and generate rules")
    prepare.add_argument("source", type=Path)
    prepare.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "init":
            if not args.config.exists():
                save_config(args.config, {"version": 1, "items": [], "excluded_roots": [], "poll_interval": 0.6})
            print(args.config)
        elif args.command == "prepare-library":
            if args.config.exists() and load_config(args.config)["items"]:
                raise ValueError("Use a new --config file; preparation never overwrites existing rules")
            from .library import prepare_library
            print(f"Prepared {prepare_library(args.source, args.output, args.config)} symbol(s)")
        elif args.command == "run":
            from .service import run
            run(args.config)
        elif args.command == "manage":
            from .manager import manage
            manage(args.config)
        else:
            load_config(args.config)
            flag = args.config.parent / "paused.flag"
            if args.command == "pause":
                flag.write_text("paused\n", encoding="utf-8")
            else:
                flag.unlink(missing_ok=True)
    except (OSError, ValueError, RuntimeError, ImportError) as error:
        parser.exit(1, f"Error: {error}\n")
