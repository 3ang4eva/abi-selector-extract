"""Command line front end for the ABI selector extractor."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from .abi import AbiError, event_topics, function_selectors, load_abi

EXIT_OK = 0
EXIT_INPUT = 1
EXIT_USAGE = 2

_SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
    kind TEXT NOT NULL,
    signature TEXT NOT NULL,
    value TEXT NOT NULL,
    PRIMARY KEY (kind, signature)
)
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="abiextract",
        description="Extract 4-byte function selectors and 32-byte event topics from an ABI JSON file.",
    )
    parser.add_argument("abi", type=Path, help="path to the ABI JSON document")
    parser.add_argument("--selectors", action="store_true", help="print function selectors")
    parser.add_argument("--events", action="store_true", help="print event topic hashes")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of text rows")
    parser.add_argument("--cache", type=Path, metavar="PATH", help="mirror results into a sqlite database")
    return parser


def collect(abi, want_selectors: bool, want_events: bool) -> dict:
    payload: dict = {}
    if want_selectors:
        payload["selectors"] = function_selectors(abi)
    if want_events:
        payload["events"] = event_topics(abi)
    return payload


def store(path: Path, payload: dict) -> None:
    rows = [(kind[:-1], sig, value) for kind, items in payload.items() for sig, value in items]
    with sqlite3.connect(path) as connection:
        connection.executescript(_SCHEMA)
        connection.executemany(
            "INSERT OR REPLACE INTO entries (kind, signature, value) VALUES (?, ?, ?)",
            rows,
        )


def render_text(payload: dict) -> None:
    for items in payload.values():
        for sig, value in items:
            print(f"{value}  {sig}")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.selectors and not args.events:
        args.selectors = args.events = True
    try:
        abi = load_abi(args.abi)
    except AbiError as exc:
        print(f"abiextract: {exc}", file=sys.stderr)
        return EXIT_INPUT
    payload = collect(abi, args.selectors, args.events)
    if args.cache is not None:
        try:
            store(args.cache, payload)
        except sqlite3.Error as exc:
            print(f"abiextract: cache write failed: {exc}", file=sys.stderr)
            return EXIT_INPUT
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        render_text(payload)
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
