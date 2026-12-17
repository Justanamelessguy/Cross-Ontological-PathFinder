#!/usr/bin/env python3
"""
Full-database monster scraper runner.

Examples:
    # Everything (default)
    python run_monster_scrape.py --all

    # One source, with a test limit
    python run_monster_scrape.py --source dnd35 --limit 10

    # Fresh download (ignore cached pages)
    python run_monster_scrape.py --source pf2e --no-cache
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "news-module"))

from monster_models import MonsterBase
from monster_scaper import MonsterScrapers


def setup_logging(level: int) -> None:
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


async def run_source(
    source: str,
    scrapers: MonsterScrapers,
    args: argparse.Namespace,
) -> list[MonsterBase]:
    """Discover, fetch, cache and parse one source."""
    use_cache = not args.no_cache

    if source == "dnd35":
        links = await scrapers.discover_dnd35(use_cache=use_cache)
    else:
        links = await scrapers.discover_pf2e(use_cache=use_cache)

    if args.limit is not None:
        # Keep every link belonging to the first N unique base URLs.
        allowed = []
        for link in links:
            if link.url not in allowed:
                if len(allowed) >= args.limit:
                    break
                allowed.append(link.url)
        links = [link for link in links if link.url in allowed]
        print(f"[DEBUG] Limited to {len(links)} links over {len(allowed)} pages")

    if args.parse_only:
        stats = {"skipped": True, "reason": "parse-only"}
    else:
        stats = await scrapers.fetch_all(links, source, force=args.no_cache)
    print(f"[{source}] fetch stats: {stats}")

    if source == "dnd35":
        return scrapers.parse_dnd35(links, include_raw_html=args.include_html)
    return scrapers.parse_pf2e(links, include_raw_html=args.include_html)


async def main_async(args: argparse.Namespace) -> int:
    scrapers = MonsterScrapers(
        cache_dir=Path(args.cache_dir),
        http_concurrency=args.concurrency,
        request_delay=args.delay,
    )
    sources = ["dnd35", "pf2e"] if args.source == "all" else [args.source]

    async with scrapers:
        all_records: list[MonsterBase] = []
        for source in sources:
            print(f"\n{'=' * 64}")
            print(f"SOURCE: {source}")
            print(f"{'=' * 64}")
            try:
                records = await run_source(source, scrapers, args)
            except Exception as exc:
                logging.getLogger(__name__).exception("Source %s failed: %s", source, exc)
                continue
            output_dir = Path(args.output_dir) / source
            scrapers.write_records(records, output_dir)
            print(f"[{source}] wrote {len(records)} JSON records to {output_dir.absolute()}")
            all_records.extend(records)

    print(f"\nTOTAL: {len(all_records)} monster records")
    return 0 if all_records else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        choices=["dnd35", "pf2e", "all"],
        default="all",
        help="Which dataset to scrape (default: all)",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Alias for --source all",
    )
    parser.add_argument("--cache-dir", default="./monster_cache")
    parser.add_argument("--output-dir", default="./monster_data")
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Only fetch the first N unique pages (for smoke tests)",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=5,
        help="Number of concurrent page fetches (default: 5)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.15,
        help="Base polite delay between requests in seconds (default: 0.15)",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Re-download pages even if cached",
    )
    parser.add_argument(
        "--parse-only",
        action="store_true",
        help="Do not fetch; only parse pages already in the cache",
    )
    parser.add_argument(
        "--include-html",
        action="store_true",
        help="Include raw HTML in each output JSON (files get much larger)",
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    parser.add_argument("-q", "--quiet", action="store_true")

    args = parser.parse_args()
    if args.all:
        args.source = "all"

    level = logging.DEBUG if args.verbose else (logging.WARNING if args.quiet else logging.INFO)
    setup_logging(level)

    try:
        return asyncio.run(main_async(args))
    except KeyboardInterrupt:
        print("\nInterrupted by user")
        return 130


if __name__ == "__main__":
    sys.exit(main())
