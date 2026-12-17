"""Small deterministic helpers shared by every pipeline stage."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]


def canonical_json(value: Any) -> str:
    """Stable JSON serialisation: sorted keys, compact separators, UTF-8 text."""
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str
    )


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_json(path: str | Path) -> Any:
    with Path(path).open(encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: str | Path, value: Any) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(canonical_json(value))
        handle.write("\n")


def write_jsonl(path: str | Path, values: list[dict[str, Any]]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        for value in values:
            handle.write(canonical_json(value) + "\n")


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def normalize_ws(text: str | None) -> str:
    """Collapse whitespace and normalise unicode punctuation/spacing."""
    if not text:
        return ""
    value = unicodedata.normalize("NFKC", str(text))
    value = value.replace("\u2013", "-").replace("\u2014", "-")
    value = value.replace("\u2019", "'").replace("\u2018", "'")
    value = value.replace("\u2022", "*").replace("\xa0", " ")
    return " ".join(value.split())


def canonical_term(text: str | None) -> str:
    """Lowercase, punctuation-insensitive canonical key used for semantic identity."""
    value = normalize_ws(text).lower()
    value = re.sub(r"[^a-z0-9]+", "_", value)
    return value.strip("_")


def to_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        match = re.fullmatch(r"[+-]?\d+", normalize_ws(value))
        if match:
            return int(match.group(0))
    return None


def to_int_signed(value: Any) -> int | None:
    """Parse signed modifiers such as ``+4``, ``-1`` or ``+10``."""
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, str):
        match = re.search(r"([+-]?\d+)", normalize_ws(value))
        if match:
            return int(match.group(1))
    return None


def stable_id(
    record_id: str, node_type: str, canonical_key: str, ordinal: int = 0
) -> str:
    """Reproducible identifier derived from record identity and semantic structure."""
    basis = f"{record_id}|{node_type}|{canonical_key}|{ordinal}"
    return f"{node_type}:{sha256_text(basis)[:16]}"


def rel_path(path: str | Path) -> str:
    """Repository-relative path for provenance, with a stable fallback."""
    target = Path(path).resolve()
    try:
        return str(target.relative_to(REPO_ROOT))
    except ValueError:
        return str(target)


def classify_exception(exc: BaseException) -> str:
    return f"{type(exc).__module__}.{type(exc).__name__}: {exc}"
