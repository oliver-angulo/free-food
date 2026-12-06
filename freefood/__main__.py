"""Command line: python -m freefood [--days 7] [--no-maybe] [--html out.html]"""

from __future__ import annotations

import argparse
import logging
import sys

from .digest import render_html, render_text
from .finder import find_free_food


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Find free food events at Vanderbilt.")
    parser.add_argument("--days", type=int, default=7, help="how many days ahead to look (default 7)")
    parser.add_argument("--no-maybe", action="store_true", help="hide low-confidence matches")
    parser.add_argument("--html", metavar="FILE", help="also write the email version to FILE")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    events = find_free_food(days=args.days, include_maybe=not args.no_maybe)
    print(render_text(events))
    if args.html:
        with open(args.html, "w", encoding="utf-8") as fh:
            fh.write(render_html(events))
        print(f"\nWrote {args.html}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
