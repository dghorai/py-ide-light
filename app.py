# app.py
import argparse
import sys
from pylaghu import __version__, main


def main_cli(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("-v", "--version", action="store_true")
    args, remaining = parser.parse_known_args(argv)

    if args.version:
        print(f"PyLaghu v{__version__}")
        return

    sys.argv = [sys.argv[0], *remaining]
    main()


if __name__ == "__main__":
    main_cli()