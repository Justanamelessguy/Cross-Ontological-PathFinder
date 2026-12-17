#!/usr/bin/env python3
"""
Terminal review UI for LLM monster matches that were not auto-classified.

Reads ``monster_equivalences_llm/not_identical.json``, shows the D&D stat block
next to the LLM's proposed PF2e match, and asks for a binary decision:

    a / Enter   approve  -> append to identical.json, remove from not_identical.json
    d / x       deny     -> append to denied.json,    remove from not_identical.json

Each decision is written immediately (atomically), so the session is resumable:
``not_identical.json`` always contains exactly the entries still to review.
"""

from __future__ import annotations

import argparse
import curses
import json
import os
import sys
import tempfile
import textwrap
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
EQUIV_DIR = ROOT / "monster_equivalences_llm"
DND_DIR = ROOT / "monster_data" / "dnd35_expanded"
PF2E_DIR = ROOT / "monster_data" / "pf2e"
INPUT_FILE = EQUIV_DIR / "not_identical.json"
APPROVED_FILE = EQUIV_DIR / "identical.json"
DENIED_FILE = EQUIV_DIR / "denied.json"


def configure(
    input_file: Path,
    approved_file: Path,
    denied_file: Path,
    dnd_dir: Path,
    pf2e_dir: Path,
) -> None:
    global INPUT_FILE, APPROVED_FILE, DENIED_FILE, DND_DIR, PF2E_DIR
    INPUT_FILE = input_file
    APPROVED_FILE = approved_file
    DENIED_FILE = denied_file
    DND_DIR = dnd_dir
    PF2E_DIR = pf2e_dir


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_list(path: Path) -> list[dict]:
    """Load a JSON list, returning an empty list if the file does not exist."""
    if not path.exists():
        return []
    data = load_json(path)
    if not isinstance(data, list):
        raise ValueError(f"{path} does not contain a JSON list")
    return data


def save_json_atomic(path: Path, data: Any) -> None:
    """Write JSON via a temp file + rename so an interrupted save cannot corrupt it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except FileNotFoundError:
            pass
        raise


def load_dnd_records(directory: Path) -> dict[str, dict]:
    records: dict[str, dict] = {}
    for path in sorted(directory.glob("*.json")):
        if path.name == "manifest.json":
            continue
        record = load_json(path)
        name = record.get("name")
        if name:
            records[name] = record
    return records


def load_pf2e_records(directory: Path) -> dict[str, dict]:
    records: dict[str, dict] = {}
    for path in sorted(directory.glob("*.json")):
        if path.name == "manifest.json":
            continue
        record = load_json(path)
        record_id = str(record.get("stat_block", {}).get("search_document", {}).get("id", ""))
        if record_id:
            records[record_id] = record
    return records


class ReviewApp:
    def __init__(self) -> None:
        self.dnd_records = load_dnd_records(DND_DIR)
        self.pf2e_records = load_pf2e_records(PF2E_DIR)
        self.approved = load_list(APPROVED_FILE)
        self.denied = load_list(DENIED_FILE)

        decided = {entry.get("dnd_name") for entry in self.approved}
        decided |= {entry.get("dnd_name") for entry in self.denied}

        entries = load_list(INPUT_FILE)
        # Safety net: never show something that already has a decision.
        self.entries = [entry for entry in entries if entry.get("dnd_name") not in decided]
        if len(self.entries) != len(entries):
            # A previous save was interrupted between the target file and the queue.
            save_json_atomic(INPUT_FILE, self.entries)

        self.index = 0
        self.scroll = 0
        self.message = ""
        self.session_approved = 0
        self.session_denied = 0

    # ------------------------------------------------------------------
    # Navigation / decisions
    # ------------------------------------------------------------------
    def move(self, delta: int) -> None:
        if not self.entries:
            return
        self.index = (self.index + delta) % len(self.entries)
        self.scroll = 0
        self.message = ""

    def scroll_view(self, delta: int) -> None:
        self.scroll = max(0, self.scroll + delta)

    def decide(self, approved: bool) -> None:
        if not self.entries:
            return
        entry = self.entries[self.index]
        result = {**entry, "reviewed_at": datetime.now().isoformat(timespec="seconds")}
        name = entry.get("pf2e_name", "")

        if approved:
            self.approved.append(result)
            save_json_atomic(APPROVED_FILE, self.approved)
            self.session_approved += 1
            label = "APPROVED"
        else:
            self.denied.append(result)
            save_json_atomic(DENIED_FILE, self.denied)
            self.session_denied += 1
            label = "DENIED"

        # Remove from the queue: the file is now exactly the unreviewed set.
        self.entries.pop(self.index)
        save_json_atomic(INPUT_FILE, self.entries)

        if self.entries:
            if self.index >= len(self.entries):
                self.index = 0
            self.message = f"{label}: {name}"
        else:
            self.index = 0
            self.message = f"{label}: {name} - queue empty!"
        self.scroll = 0

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------
    @staticmethod
    def wrapped(text: str, width: int) -> list[str]:
        lines: list[str] = []
        for raw in str(text).splitlines():
            lines.extend(textwrap.wrap(raw, width=max(4, width)) or [""])
        return lines

    @staticmethod
    def display(value: Any) -> str:
        if isinstance(value, list):
            return ", ".join(str(item) for item in value)
        return str(value)

    def dnd_lines(self, width: int) -> list[str]:
        entry = self.entries[self.index]
        record = self.dnd_records.get(entry.get("dnd_name", "")) or {}
        lines: list[str] = [
            f"NAME: {entry.get('dnd_name', '')}",
            f"URL:  {record.get('page_url') or entry.get('dnd_url') or ''}",
        ]
        source = record.get("source_name") or record.get("source")
        if source:
            lines.append(f"SOURCE: {source}")
        lines.append("")
        lines.append("--- STAT BLOCK ---")

        stat_block = record.get("stat_block") or {}
        if stat_block:
            for label, values in stat_block.items():
                if isinstance(values, list):
                    value = " | ".join(str(item) for item in values)
                else:
                    value = str(values)
                for i, part in enumerate(self.wrapped(value, width - 14)):
                    prefix = f"{label}:" if i == 0 else " " * (len(label) + 1)
                    lines.append(f"  {prefix} {part}")
        else:
            lines.append("  (no D&D record found)")

        lines.append("")
        lines.append("--- DESCRIPTION ---")
        lines.extend(self.wrapped(record.get("description") or "(no description)", width))
        return lines

    def match_lines(self, width: int) -> list[str]:
        entry = self.entries[self.index]
        record = self.pf2e_records.get(str(entry.get("pf2e_id", ""))) or {}
        doc = record.get("stat_block", {}).get("search_document", {})

        lines: list[str] = [
            f"PROPOSED: {entry.get('pf2e_name', '')}",
            f"URL: {entry.get('pf2e_url', '')}",
            f"LLM confidence: {entry.get('confidence')}   "
            f"Deterministic score: {entry.get('deterministic_score')}",
            "",
            "--- LLM REASON ---",
        ]
        lines.extend(self.wrapped(entry.get("reason") or "(no reason)", width))
        lines.append("")
        lines.append("--- MATCH DETAILS ---")
        details = [
            f"Level: {self.display(doc.get('level', entry.get('level_from_data', '?')))}",
            f"Size: {self.display(doc.get('size', '?'))}",
            f"Traits: {self.display(doc.get('trait', ''))}",
            f"AC: {doc.get('ac', '?')}  HP: {doc.get('hp', '?')}",
            f"Fort/Ref/Will: {doc.get('fortitude_save', '?')}/"
            f"{doc.get('reflex_save', '?')}/{doc.get('will_save', '?')}",
            f"Source: {self.display(doc.get('primary_source', record.get('metadata', {}).get('source_book', '?')))}",
        ]
        for detail in details:
            lines.extend(self.wrapped(detail, width))

        lines.append("")
        lines.append("--- STAT BLOCK ---")
        stat_block = record.get("stat_block", {}).get("stat_block") or {}
        if stat_block:
            for label, value in stat_block.items():
                for i, part in enumerate(self.wrapped(value, width - 14)):
                    prefix = f"{label}:" if i == 0 else " " * (len(label) + 1)
                    lines.append(f"  {prefix} {part}")
        else:
            lines.append("  (no PF2e record found)")
        return lines

    def draw(self, stdscr: Any) -> None:
        height, width = curses.LINES, curses.COLS
        stdscr.clear()
        if height < 10 or width < 60:
            stdscr.addstr(0, 0, "Terminal too small (need 60x10)")
            stdscr.refresh()
            return
        if not self.entries:
            stdscr.addstr(0, 0, "No entries left to review. Press any key.")
            stdscr.refresh()
            return

        remaining = len(self.entries)
        header = (
            f" Review {self.index + 1}/{remaining}  |  remaining {remaining}  |  "
            f"session +{self.session_approved}/-{self.session_denied}"
        )
        stdscr.attron(curses.A_REVERSE)
        stdscr.addnstr(0, 0, header.ljust(width - 1), width - 1)
        stdscr.attroff(curses.A_REVERSE)

        pane_top = 2
        pane_height = height - pane_top - 1
        left_width = width // 2 - 2
        right_x = width // 2 + 1
        right_width = width - right_x - 1

        left_lines = self.dnd_lines(left_width)
        right_lines = self.match_lines(right_width)
        visible = max(0, pane_height - 1)

        for row in range(visible):
            idx = self.scroll + row
            if idx < len(left_lines):
                stdscr.addnstr(pane_top + row, 0, left_lines[idx][:left_width], left_width)
            if idx < len(right_lines):
                stdscr.addnstr(pane_top + row, right_x, right_lines[idx][:right_width], right_width)

        footer = " a/Enter: APPROVE | d/x: DENY | n/p: monsters | arrows: scroll | q: quit "
        if self.message:
            footer = " " + self.message + "  |  " + footer.strip()
        stdscr.attron(curses.A_REVERSE)
        stdscr.addnstr(height - 1, 0, footer[: width - 1].ljust(width - 1), width - 1)
        stdscr.attroff(curses.A_REVERSE)
        stdscr.refresh()

    def run(self, stdscr: Any) -> None:
        curses.curs_set(0)
        stdscr.keypad(True)
        while True:
            self.draw(stdscr)
            key = stdscr.getch()

            if key in (ord("q"), 27):
                break
            if key in (ord("a"), 10, 13, curses.KEY_ENTER):
                self.decide(approved=True)
                if not self.entries:
                    break
            elif key in (ord("d"), ord("x")):
                self.decide(approved=False)
                if not self.entries:
                    break
            elif key in (ord("n"), curses.KEY_RIGHT):
                self.move(1)
            elif key in (ord("p"), curses.KEY_LEFT):
                self.move(-1)
            elif key in (curses.KEY_DOWN, ord("j")):
                self.scroll_view(1)
            elif key in (curses.KEY_UP, ord("k")):
                self.scroll_view(-1)
            elif key == curses.KEY_NPAGE:
                self.scroll_view(10)
            elif key == curses.KEY_PPAGE:
                self.scroll_view(-10)
            elif key == curses.KEY_RESIZE:
                pass


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--equiv-dir", default=str(EQUIV_DIR))
    parser.add_argument("--dnd-dir", default=str(DND_DIR))
    parser.add_argument("--pf2e-dir", default=str(PF2E_DIR))
    parser.add_argument("--input-file", default=None, help="queue of unreviewed entries")
    parser.add_argument("--approved-file", default=None, help="entries approved so far")
    parser.add_argument("--denied-file", default=None, help="entries denied so far")
    args = parser.parse_args()

    equiv_dir = Path(args.equiv_dir)
    configure(
        input_file=Path(args.input_file) if args.input_file else equiv_dir / "not_identical.json",
        approved_file=Path(args.approved_file) if args.approved_file else equiv_dir / "identical.json",
        denied_file=Path(args.denied_file) if args.denied_file else equiv_dir / "denied.json",
        dnd_dir=Path(args.dnd_dir),
        pf2e_dir=Path(args.pf2e_dir),
    )

    missing = [path for path in (INPUT_FILE, DND_DIR, PF2E_DIR) if not path.exists()]
    if missing:
        print("Missing inputs:", ", ".join(str(path) for path in missing))
        sys.exit(1)

    app = ReviewApp()
    if not app.entries:
        print(f"No monsters left to review in {INPUT_FILE}")
        return

    try:
        curses.wrapper(app.run)
    except KeyboardInterrupt:
        pass

    print(
        f"\nSession approved {app.session_approved}, denied {app.session_denied}. "
        f"{len(app.entries)} still queued in {INPUT_FILE}"
    )
    print(f"Approved file: {APPROVED_FILE}")
    print(f"Denied file:   {DENIED_FILE}")


if __name__ == "__main__":
    main()
