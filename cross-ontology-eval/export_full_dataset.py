#!/usr/bin/env python3
"""
export_full_dataset.py -- one-file SRD exporter for sharing.

Produces a complete, un-matched ("pre-sorting") monster dataset from both SRDs:

  * Pathfinder 2e       -> Archives of Nethys Elasticsearch index (all creatures)
  * D&D 3.5e            -> d20srd.org monster index, with every multi-column
                           stat block split into its own variant record
                           (e.g. "Air Elemental, Small", "Five-Headed Hydra").

Only the D&D 3.5e side is split; PF2e records are stored as-is.

Everything is written into a dedicated folder so the existing pipeline data
(monster_data/dnd35, monster_data/dnd35_expanded, monster_data/pf2e) is left
untouched. Output layout (default):

    monster_data/full_dataset/
        pf2e/                4128 PF2e monsters
        dnd35/               419 raw D&D 3.5e records
        dnd35_expanded/      557 D&D 3.5e records after splitting
        equivalences/        human-reviewed D&D 3.5e -> PF2e mappings
        *_manifest.json      counts for each dataset

The exporter refuses to replace a previous export unless --overwrite is given.

Usage
-----
    ./.venv/bin/python export_full_dataset.py                 # write monster_data/full_dataset
    ./.venv/bin/python export_full_dataset.py --source dnd35
    ./.venv/bin/python export_full_dataset.py --source pf2e
    ./.venv/bin/python export_full_dataset.py --parse-only    # rebuild from cache, no network
    ./.venv/bin/python export_full_dataset.py --no-cache      # re-download everything
    ./.venv/bin/python export_full_dataset.py --limit 18      # smoke test
    ./.venv/bin/python export_full_dataset.py --overwrite     # replace an old export

Dependencies: beautifulsoup4 and (optionally) curl_cffi. Both are already in
this repo's ./.venv. If curl_cffi is missing the script falls back to urllib,
but d20srd.org may reject plain urllib requests.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup

try:  # Browser-impersonating HTTP client (needed for d20srd / AoN).
    from curl_cffi import requests as curl_requests

    _HAVE_CURL = True
except Exception:  # pragma: no cover - fallback path
    curl_requests = None
    _HAVE_CURL = False


# =============================================================================
# Constants
# =============================================================================

D20SRD_INDEX = "https://www.d20srd.org/indexes/monsters.htm"
D20SRD_PREFIX = "/srd/monsters/"
D20SRD_EXCLUDE = {"intro.htm", "index.htm"}

AON_SEARCH_URL = "https://elasticsearch.aonprd.com/aon/_search?stats=search"
AON_QUERY = "category:creature npc:false"
AON_SOURCE_FIELDS = [
    "id", "name", "url", "level", "ac", "hp", "hp_raw", "perception",
    "fortitude_save", "reflex_save", "will_save", "strength", "dexterity",
    "constitution", "intelligence", "wisdom", "charisma", "rarity",
    "alignment", "size", "traits", "trait", "primary_source", "category",
    "npc", "markdown",
]

DND_SOURCE_LABEL = "D&D 3.5e SRD (d20srd.org)"
PF2E_SOURCE_LABEL = "Pathfinder 2e (Archives of Nethys)"

CLASS_WORDS = {
    "warrior", "wizard", "fighter", "barbarian", "cleric", "rogue", "ranger",
    "bard", "sorcerer", "druid", "paladin", "monk", "level", "archer", "adept",
}

# Human-reviewed D&D 3.5e -> Pathfinder 2e equivalences: (dnd_name, pf2e_id).
REVIEWED_EQUIVALENCES: list[tuple[str, str]] = [
    ("Air Elemental, Elder", "creature-2976"),
    ("Angel, Astral Deva", "creature-16"),
    ("Angel, Planetar", "creature-544"),
    ("Angel, Solar", "creature-545"),
    ("Animated Object, Huge", "creature-2821"),
    ("Animated Object, Medium", "creature-2820"),
    ("Ankheg", "creature-2822"),
    ("Annis", "creature-256"),
    ("Assassin Vine", "creature-555"),
    ("Athach", "creature-556"),
    ("Babau", "creature-598"),
    ("Badger", "creature-4276"),
    ("Balor", "creature-104"),
    ("Barbed Devil (Hamatula)", "creature-609"),
    ("Basilisk", "creature-3993"),
    ("Bear, Black", "creature-566"),
    ("Bear, Polar", "creature-567"),
    ("Bearded Devil (Barbazu)", "creature-110"),
    ("Bebilith", "creature-568"),
    ("Behir", "creature-569"),
    ("Belker", "creature-648"),
    ("Bison", "creature-4283"),
    ("Black Dragon", "creature-128"),
    ("Black Pudding", "creature-323"),
    ("Blink Dog", "creature-571"),
    ("Blue Dragon", "creature-132"),
    ("Boar", "creature-2854"),
    ("Bodak", "creature-573"),
    ("Bone Devil (Osyluth)", "creature-608"),
    ("Bralani", "creature-559"),
    ("Brass Dragon", "creature-144"),
    ("Bronze Dragon", "creature-147"),
    ("Bugbear", "creature-2860"),
    ("Bulette", "creature-61"),
    ("Camel", "creature-4291"),
    ("Cauchemar", "creature-3106"),
    ("Centaur", "creature-76"),
    ("Choker", "creature-583"),
    ("Chuul", "creature-81"),
    ("Clay Golem", "creature-240"),
    ("Cloaker", "creature-82"),
    ("Cloud Giant", "creature-3015"),
    ("Cockatrice", "creature-2883"),
    ("Copper Dragon", "creature-150"),
    ("Crocodile", "creature-2887"),
    ("Dark Naga", "creature-306"),
    ("Darkmantle", "creature-2180"),
    ("Deinonychus", "creature-2916"),
    ("Destrachan", "creature-605"),
    ("Devourer", "creature-612"),
    ("Dire Wolf", "creature-3242"),
    ("Dire Wolverine", "creature-863"),
    ("Dog", "creature-2924"),
    ("Dog, Riding", "creature-2925"),
    ("Doppelganger", "creature-126"),
    ("Dragon Turtle", "creature-2956"),
    ("Dread Wraith", "creature-865"),
    ("Dretch", "creature-1109"),
    ("Drider", "creature-207"),
    ("Dryad", "creature-3112"),
    ("Eagle", "creature-2968"),
    ("Eagle, Giant", "creature-2969"),
    ("Eight-Headed Hydra", "creature-3064"),
    ("Elder Black Pudding", "creature-2316"),
    ("Elephant", "creature-2993"),
    ("Erinyes", "creature-4971"),
    ("Ettercap", "creature-407"),
    ("Ettin", "creature-204"),
    ("Fire Giant", "creature-3014"),
    ("Flesh Golem", "creature-238"),
    ("Formian Queen", "creature-1672"),
    ("Formian Worker", "creature-1670"),
    ("Frost Giant", "creature-3013"),
    ("Frost Worm", "creature-677"),
    ("Gargoyle", "creature-3001"),
    ("Gelatinous Cube", "creature-321"),
    ("Ghaele", "creature-37"),
    ("Ghast", "creature-219"),
    ("Ghoul", "creature-218"),
    ("Giant Ant, Queen", "creature-2824"),
    ("Giant Ant, Soldier", "creature-2824"),
    ("Giant Praying Mantis", "creature-3094"),
    ("Giant Stag Beetle", "creature-2853"),
    ("Giant Wasp", "creature-3233"),
    ("Gibbering Mouther", "creature-227"),
    ("Glabrezu", "creature-101"),
    ("Gold Dragon", "creature-153"),
    ("Gorgon", "creature-686"),
    ("Gray Ooze", "creature-753"),
    ("Greater Barghest", "creature-43"),
    ("Greater Shadow", "creature-3187"),
    ("Green Dragon", "creature-135"),
    ("Green Hag", "creature-255"),
    ("Grick", "creature-2478"),
    ("Griffon", "creature-3034"),
    ("Grig", "creature-390"),
    ("Guardian Naga", "creature-307"),
    ("Gynosphinx", "creature-3205"),
    ("Harpy", "creature-3046"),
    ("Hell Hound", "creature-3047"),
    ("Hezrou", "creature-601"),
    ("Hieracosphinx", "creature-1317"),
    ("Hill Giant", "creature-220"),
    ("Homunculus", "creature-3056"),
    ("Horned Devil (Cornugon)", "creature-611"),
    ("Horse, Light", "creature-3058"),
    ("Hound Archon", "creature-551"),
    ("Hyena", "creature-3065"),
    ("Ice Devil (Gelugon)", "creature-113"),
    ("Imp", "creature-3067"),
    ("Invisible Stalker", "creature-179"),
    ("Iron Golem", "creature-242"),
    ("Kapoacinth", "creature-2060"),
    ("Kobold", "creature-272"),
    ("Kolyarut", "creature-10"),
    ("Kraken", "creature-3075"),
    ("Lacedon", "creature-1865"),
    ("Lamia", "creature-3077"),
    ("Lantern Archon", "creature-30"),
    ("Lemure", "creature-108"),
    ("Leopard", "creature-2865"),
    ("Lillend", "creature-36"),
    ("Lion", "creature-2866"),
    ("Manta Ray", "creature-786"),
    ("Manticore", "creature-3093"),
    ("Marilith", "creature-103"),
    ("Marut", "creature-538"),
    ("Medusa", "creature-3096"),
    ("Mimic", "creature-4475"),
    ("Minotaur", "creature-301"),
    ("Mohrg", "creature-729"),
    ("Monkey", "creature-1231"),
    ("Monstrous Centipede, Colossal", "creature-582"),
    ("Monstrous Centipede, Huge", "creature-581"),
    ("Monstrous Scorpion, Large", "creature-3175"),
    ("Monstrous Scorpion, Medium", "creature-795"),
    ("Monstrous Spider, Medium", "creature-4007"),
    ("Mummy", "creature-735"),
    ("Nalfeshnee", "creature-602"),
    ("Nessian Warhound", "creature-260"),
    ("Night Hag", "creature-257"),
    ("Nightmare", "creature-3105"),
    ("Nightmare, Cauchemar", "creature-3106"),
    ("Nixie", "creature-4489"),
    ("Ochre Jelly", "creature-322"),
    ("Octopus", "creature-745"),
    ("Octopus, Giant", "creature-820"),
    ("Orca", "creature-2927"),
    ("Otyugh", "creature-327"),
    ("Owlbear", "creature-328"),
    ("Pegasus", "creature-3134"),
    ("Phase Spider", "creature-4398"),
    ("Pit Fiend", "creature-114"),
    ("Pixie", "creature-3212"),
    ("Pony", "creature-3057"),
    ("Pony, War", "creature-3059"),
    ("Purple Worm", "creature-73"),
    ("Quasit", "creature-97"),
    ("Rakshasa", "creature-345"),
    ("Raven", "creature-781"),
    ("Red Dragon", "creature-138"),
    ("Remorhaz", "creature-351"),
    ("Rhinoceros", "creature-3168"),
    ("Roc", "creature-3170"),
    ("Roper", "creature-353"),
    ("Rust Monster", "creature-354"),
    ("Satyr", "creature-3173"),
    ("Sea Hag", "creature-3040"),
    ("Seven-Headed Hydra", "creature-3064"),
    ("Shadow", "creature-3186"),
    ("Shambling Mound", "creature-364"),
    ("Shocker Lizard", "creature-802"),
    ("Silver Dragon", "creature-155"),
    ("Skum", "creature-3"),
    ("Spectre", "creature-812"),
    ("Spirit Naga", "creature-737"),
    ("Squid, Giant", "creature-820"),
    ("Stone Giant", "creature-3012"),
    ("Stone Golem", "creature-241"),
    ("Storm Giant", "creature-225"),
    ("Succubus", "creature-2897"),
    ("Tarrasque", "creature-490"),
    ("Tendriculos", "creature-823"),
    ("Thoqqua", "creature-2185"),
    ("Tiger", "creature-2867"),
    ("Triceratops", "creature-2921"),
    ("Triton", "creature-830"),
    ("Troll", "creature-395"),
    ("Trumpet Archon", "creature-552"),
    ("Tyrannosaurus", "creature-2923"),
    ("Unicorn", "creature-3223"),
    ("Vampire Spawn", "creature-399"),
    ("Vargouille", "creature-2477"),
    ("Violet Fungus", "creature-853"),
    ("Vrock", "creature-100"),
    ("Warhorse, Heavy", "creature-3060"),
    ("Weasel", "creature-1364"),
    ("Wereboar, Boar Form", "creature-857"),
    ("Wereboar, Human Form", "creature-857"),
    ("Wereboar, Hybrid Form", "creature-857"),
    ("White Dragon", "creature-140"),
    ("Wight", "creature-859"),
    ("Will-O\u2019-Wisp", "creature-3240"),
    ("Winter Wolf", "creature-403"),
    ("Wolverine", "creature-862"),
    ("Wyvern", "creature-2961"),
    ("Xill", "creature-866"),
    ("Yeth Hound", "creature-870"),
    ("Zelekhut", "creature-537"),
]


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


# =============================================================================
# HTTP layer (cache-aware, retrying, browser-impersonating)
# =============================================================================


class Http:
    """Tiny cached HTTP helper for both sources."""

    def __init__(self, cache_dir: Path, *, delay: float = 0.15, use_cache: bool = True,
                 parse_only: bool = False):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.delay = max(0.0, delay)
        self.use_cache = use_cache
        self.parse_only = parse_only
        if _HAVE_CURL:
            self.session = curl_requests.Session(
                impersonate="chrome124",
                timeout=45,
                headers={
                    "Accept": "*/*",
                    "Accept-Language": "en-US,en;q=0.9",
                },
            )
        else:
            self.session = None

    # -- cache ---------------------------------------------------------------
    def _path(self, source: str, name: str, suffix: str) -> Path:
        folder = self.cache_dir / source
        folder.mkdir(parents=True, exist_ok=True)
        return folder / f"{name}{suffix}"

    # -- politeness ----------------------------------------------------------
    def _polite(self) -> None:
        if self.delay:
            time.sleep(self.delay * random.uniform(0.7, 1.3))

    # -- raw requests --------------------------------------------------------
    def _get(self, url: str, retries: int = 4) -> str:
        last: Exception | None = None
        for attempt in range(retries):
            try:
                if self.session is not None:
                    resp = self.session.get(url, timeout=45)
                    resp.raise_for_status()
                    text = resp.text
                else:
                    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                    with urllib.request.urlopen(req, timeout=45) as resp:
                        text = resp.read().decode("utf-8", errors="replace")
                self._polite()
                return text
            except Exception as exc:  # noqa: BLE001
                last = exc
                if attempt < retries - 1:
                    time.sleep(min(2 ** attempt, 20))
        raise RuntimeError(f"GET failed for {url}: {last}") from last

    def _post_json(self, url: str, body: dict, retries: int = 4) -> dict:
        last: Exception | None = None
        for attempt in range(retries):
            try:
                if self.session is not None:
                    resp = self.session.post(url, json=body, timeout=60)
                    resp.raise_for_status()
                    data = resp.json()
                else:
                    payload = json.dumps(body).encode("utf-8")
                    req = urllib.request.Request(
                        url, data=payload, method="POST",
                        headers={"Content-Type": "application/json"},
                    )
                    with urllib.request.urlopen(req, timeout=60) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                self._polite()
                return data
            except Exception as exc:  # noqa: BLE001
                last = exc
                if attempt < retries - 1:
                    time.sleep(min(2 ** attempt, 20))
        raise RuntimeError(f"POST failed for {url}: {last}") from last

    # -- cached variants -----------------------------------------------------
    def get_cached(self, url: str, source: str, name: str, suffix: str = ".html") -> str | None:
        path = self._path(source, name, suffix)
        if self.use_cache and path.is_file():
            return path.read_text(encoding="utf-8")
        if self.parse_only:
            print(f"  [skip] not cached: {source}/{name}{suffix}")
            return None
        text = self._get(url)
        path.write_text(text, encoding="utf-8")
        return text

    def post_json_cached(self, url: str, body: dict, source: str, name: str) -> dict | None:
        path = self._path(source, name, ".json")
        if self.use_cache and path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
        if self.parse_only:
            print(f"  [skip] not cached: {source}/{name}.json")
            return None
        data = self._post_json(url, body)
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return data


# =============================================================================
# Shared helpers
# =============================================================================


def normalize_slug(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "_", value)
    return value.strip("_")[:180] or "unnamed"


def norm_name(value: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", value.lower()).split())


def name_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def prepare_output_dir(directory: Path, overwrite: bool) -> None:
    """Create a dataset folder, refusing to replace a previous export."""
    directory.mkdir(parents=True, exist_ok=True)
    existing = list(directory.glob("*.json"))
    if existing and not overwrite:
        raise RuntimeError(
            f"{directory} already contains {len(existing)} JSON files; "
            "pass --overwrite to replace this export"
        )
    for stale in existing:
        stale.unlink()


# =============================================================================
# D&D 3.5e parsing (ported from monster_utils.py)
# =============================================================================


def parse_d20srd_index(html: str) -> list[dict]:
    """Parse every monster link from d20srd.org's monster index page."""
    soup = BeautifulSoup(html, "html.parser")
    found: dict[tuple[str, str], dict] = {}

    for anchor_tag in soup.find_all("a", href=True):
        href = str(anchor_tag["href"]).strip()
        if D20SRD_PREFIX not in href:
            continue
        rel = href.split(D20SRD_PREFIX, 1)[1]
        if rel in D20SRD_EXCLUDE or not rel:
            continue

        base, _, anchor = rel.partition("#")
        name = anchor_tag.get_text(" ", strip=True)
        if not name:
            continue

        url = f"https://www.d20srd.org{D20SRD_PREFIX}{base}"
        key = (url, anchor)
        link = {"name": name, "url": url, "anchor": anchor}
        # Prefer the longer, more descriptive name for a given (url, anchor).
        if key not in found or len(name) > len(found[key]["name"]):
            found[key] = link

    return list(found.values())


def parse_d20srd_stat_table(soup: BeautifulSoup) -> dict[str, list[str]]:
    """Parse the ``table.statBlock`` rows into label -> value(s)."""
    result: dict[str, list[str]] = {}
    table = soup.find("table", class_="statBlock")
    if table is None:
        return result

    for row in table.find_all("tr"):
        if "colHead" in (row.get("class") or []):
            continue
        th = row.find("th")
        if th is None:
            continue
        label = th.get_text(" ", strip=True).rstrip(":").strip()
        if not label:
            continue
        values = [
            td.get_text(" ", strip=True)
            for td in row.find_all("td", recursive=False)
            if td.get_text(strip=True)
        ]
        if values:
            result[label] = values
    return result


def parse_d20srd_table_columns(soup: BeautifulSoup) -> dict:
    """Return column headers and rows from a multi-column stat table."""
    table = soup.find("table", class_="statBlock")
    if table is None:
        return {}
    headers: list[str] = []
    head_row = table.find("tr", class_="colHead")
    if head_row is not None:
        headers = [
            th.get_text(" ", strip=True)
            for th in head_row.find_all("th")
            if th.get_text(strip=True)
        ]
    rows: list[tuple[str, list[str]]] = []
    for row in table.find_all("tr"):
        if "colHead" in (row.get("class") or []):
            continue
        th = row.find("th")
        if th is None:
            continue
        label = th.get_text(" ", strip=True).rstrip(":").strip()
        values = [
            td.get_text(" ", strip=True)
            for td in row.find_all("td", recursive=False)
        ]
        if label and values:
            rows.append((label, values))
    return {"headers": headers, "rows": rows}


def split_d20srd_page(html: str, anchor: str = "") -> tuple[dict, dict]:
    """Extract one monster section (name, stat_block, description, raw_html)."""
    soup = BeautifulSoup(html, "html.parser")

    headings = []
    h1 = soup.find("h1")
    if h1 is not None:
        headings.append(h1)
    headings.extend(
        h for h in soup.find_all(["h2", "h3", "h4"])
        if h.get("id") and h is not h1
    )
    headings.sort(key=lambda tag: (tag.sourceline or 0))

    sections: dict[str, dict] = {}
    for index, heading in enumerate(headings):
        heading_id = heading.get("id", "")
        name = heading.get_text(" ", strip=True)
        name = re.sub(r"\s+click to see monster\s*$", "", name).strip()

        next_heading = headings[index + 1] if index + 1 < len(headings) else None
        chunks: list[str] = []
        node = heading
        while node is not None and node is not next_heading:
            chunks.append(str(node))
            node = node.next_sibling

        section_html = "".join(chunks)
        section_soup = BeautifulSoup(section_html, "html.parser")
        stat_block = parse_d20srd_stat_table(section_soup)
        for tag in section_soup(["script", "style", "table"]):
            tag.decompose()
        description = section_soup.get_text("\n", strip=True)

        key = heading_id or "__main__"
        sections[key] = {
            "name": name,
            "stat_block": stat_block,
            "description": description,
            "raw_html": section_html,
        }

    # Variant sections often borrow a column from a shared multi-column table.
    columns = parse_d20srd_table_columns(soup)
    if columns and len(columns["headers"]) > 1:
        for key, section in sections.items():
            if section["stat_block"]:
                continue
            wanted = section["name"].lower()
            column_index = None
            for i, header in enumerate(columns["headers"]):
                if wanted in header.lower() or header.lower() in wanted:
                    column_index = i
                    break
            if column_index is None and key == "__main__":
                column_index = 0
            if column_index is not None:
                section["stat_block"] = {
                    label: [values[column_index]] if column_index < len(values) else []
                    for label, values in columns["rows"]
                }

    selected = sections.get(anchor) if anchor else sections.get("__main__")
    if selected is None:
        selected = next(iter(sections.values()), {})
    return selected, sections


# =============================================================================
# D&D 3.5e variant expansion (ported from monster_variants.py)
# =============================================================================


def is_class_suffix(suffix: str) -> bool:
    return any(word in suffix.lower() for word in CLASS_WORDS)


def resolve_target(header: str, existing: dict[str, dict]) -> tuple[str | None, bool]:
    """Return (record_name, merged) for a variant column header."""
    hkey = name_key(header)
    hnorm = norm_name(header)
    for name in existing:
        if name_key(name) == hkey:
            return name, True
    for name in existing:
        nname = norm_name(name)
        if not nname:
            continue
        if hnorm.startswith(nname + ","):
            suffix = hnorm[len(nname) + 1:].strip()
            if is_class_suffix(suffix):
                return name, True
        if hnorm.startswith(nname + " ("):
            return name, True
    # No fuzzy fallback: "Air Elemental, Small" must not merge into "Water Elemental, Small".
    return None, False


def dnd_cache_name(page_url: str) -> str:
    return normalize_slug(page_url.split("//", 1)[-1])


def expand_variants(records: list[dict], cache_dir: Path) -> dict:
    """Split multi-column stat blocks into individual variant records."""
    by_name: dict[str, dict] = {rec["name"]: rec for rec in records}
    created: list[dict] = []
    group_parents: set[str] = set()
    merge_notes: list[str] = []
    processed: set[tuple[str, str]] = set()

    for record in list(records):
        meta = record.get("metadata", {})
        page_url = meta.get("base_url") or record.get("page_url", "")
        anchor = record.get("anchor", "")
        page = cache_dir / "dnd35" / f"{dnd_cache_name(page_url)}.html"
        if not page.is_file():
            continue
        section_key = (str(page), anchor)
        if section_key in processed:
            continue
        processed.add(section_key)

        html = page.read_text(encoding="utf-8")
        section, _ = split_d20srd_page(html, anchor)
        section_html = section.get("raw_html", "")
        if not section_html:
            continue
        soup = BeautifulSoup(section_html, "html.parser")
        tables = soup.find_all("table", class_="statBlock")
        if not tables:
            continue

        parent_name = section.get("name") or record["name"]

        for table_index, table in enumerate(tables):
            columns = parse_d20srd_table_columns(BeautifulSoup(str(table), "html.parser"))
            rows = columns.get("rows", [])
            if not rows:
                continue
            max_values = max(len(values) for _, values in rows)
            if max_values < 2:
                continue
            headers = columns.get("headers", [])
            if len(headers) < 2:
                continue

            for column_index, header in enumerate(headers):
                if not header or column_index >= max_values:
                    continue
                target_name, merged = resolve_target(header, by_name)
                stat_block = {
                    label: [values[column_index]] if column_index < len(values) else [""]
                    for label, values in rows
                }
                shared_meta = {
                    "source_table": table_index,
                    "source_column": column_index,
                    "column_header": header,
                }
                if merged and target_name is not None:
                    target = by_name[target_name]
                    target["stat_block"] = stat_block
                    target.setdefault("metadata", {}).update(shared_meta)
                    target["metadata"]["variant_merged"] = True
                    merge_notes.append(f"{header} -> {target_name}")
                    continue

                variant = {
                    "name": header,
                    "source": DND_SOURCE_LABEL,
                    "page_url": f"{page_url}#{anchor}" if anchor else page_url,
                    "anchor": anchor,
                    "extracted_at": record.get("extracted_at", utc_now()),
                    "stat_block": stat_block,
                    "description": section.get("description", ""),
                    "metadata": {
                        **shared_meta,
                        "is_variant": True,
                        "variant_of": parent_name,
                        "base_url": page_url,
                        "index_name": header,
                    },
                }
                created.append(variant)
                by_name[header] = variant
                group_parents.add(parent_name)

    # Parents that were split are containers, not creatures.
    for name in group_parents:
        target = by_name.get(name)
        if target is not None and not target.get("metadata", {}).get("variant_merged"):
            target.setdefault("metadata", {})["is_group"] = True

    return {
        "records": list(by_name.values()),
        "original": len(records),
        "new_variants": created,
        "merged_columns": merge_notes,
        "group_parents": group_parents,
    }


# =============================================================================
# Dataset 1: D&D 3.5e
# =============================================================================


def scrape_dnd35(output_dir: Path, cache_dir: Path, http: Http, *,
                 limit: int | None = None, overwrite: bool = False) -> dict:
    print("[dnd35] Fetching monster index ...")
    index_name = "index_monsters"
    index_html = http.get_cached(D20SRD_INDEX, "dnd35", index_name, ".html")
    if not index_html:
        raise RuntimeError("d20srd monster index is unavailable (not cached and download failed)")

    links = parse_d20srd_index(index_html)
    print(f"[dnd35] Index lists {len(links)} monsters across "
          f"{len({link['url'] for link in links})} pages")

    # Fetch one HTML page per unique base URL, caching as we go.
    unique_urls: list[str] = []
    seen: set[str] = set()
    for link in links:
        if link["url"] not in seen:
            seen.add(link["url"])
            unique_urls.append(link["url"])
    if limit is not None:
        unique_urls = unique_urls[:limit]
        allowed = set(unique_urls)
        links = [link for link in links if link["url"] in allowed]

    fetched = cached = failed = 0
    for i, url in enumerate(unique_urls, start=1):
        name = dnd_cache_name(url)
        path = cache_dir / "dnd35" / f"{name}.html"
        existed = path.is_file()
        try:
            html = http.get_cached(url, "dnd35", name, ".html")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"  [dnd35] failed {url}: {exc}")
            continue
        if html is None:
            failed += 1
        elif existed:
            cached += 1
        else:
            fetched += 1
        if i % 50 == 0:
            print(f"[dnd35]   {i}/{len(unique_urls)} pages ({fetched} new, {cached} cached, {failed} failed)")

    # Parse one raw record per index link.
    raw_records: list[dict] = []
    for link in links:
        page_url = link["url"]
        name = normalize_slug(page_url.split("//", 1)[-1])
        cache_file = cache_dir / "dnd35" / f"{name}.html"
        if not cache_file.is_file():
            continue
        html = cache_file.read_text(encoding="utf-8")
        section, _ = split_d20srd_page(html, link["anchor"])
        if not section:
            continue
        record = {
            "name": link["name"] or section.get("name", ""),
            "source": DND_SOURCE_LABEL,
            "page_url": f"{page_url}#{link['anchor']}" if link["anchor"] else page_url,
            "anchor": link["anchor"],
            "extracted_at": utc_now(),
            "stat_block": section.get("stat_block", {}),
            "description": section.get("description", ""),
            "metadata": {
                "index_name": link["name"],
                "section_name": section.get("name", ""),
                "base_url": page_url,
            },
        }
        raw_records.append(record)

    print(f"[dnd35] Parsed {len(raw_records)} raw records; expanding multi-column tables ...")
    expanded = expand_variants(raw_records, cache_dir)

    # Write raw dataset.
    raw_dir = output_dir / "dnd35"
    prepare_output_dir(raw_dir, overwrite)
    for record in raw_records:
        slug = "dnd35_" + normalize_slug(record["name"])
        write_json(raw_dir / f"{slug}.json", record)
    write_json(raw_dir / "manifest.json", {
        "count": len(raw_records),
        "sources": [DND_SOURCE_LABEL],
        "generated_at": utc_now(),
        "split": False,
    })

    # Write expanded dataset.
    exp_dir = output_dir / "dnd35_expanded"
    prepare_output_dir(exp_dir, overwrite)
    for record in expanded["records"]:
        slug = "dnd35_" + normalize_slug(record["name"])
        write_json(exp_dir / f"{slug}.json", record)
    write_json(exp_dir / "manifest.json", {
        "count": len(expanded["records"]),
        "original": expanded["original"],
        "new_variants": len(expanded["new_variants"]),
        "merged_columns": len(expanded["merged_columns"]),
        "group_parents": sorted(expanded["group_parents"]),
        "sources": [DND_SOURCE_LABEL],
        "generated_at": utc_now(),
        "split": True,
    })

    print(f"[dnd35] Raw:      {len(raw_records)} -> {raw_dir}")
    print(f"[dnd35] Expanded: {len(expanded['records'])} "
          f"({len(expanded['new_variants'])} new variants, "
          f"{len(expanded['merged_columns'])} merged columns) -> {exp_dir}")
    return {
        "raw": len(raw_records),
        "expanded": len(expanded["records"]),
        "new_variants": len(expanded["new_variants"]),
        "merged_columns": len(expanded["merged_columns"]),
        "raw_records": raw_records,
        "expanded_records": expanded["records"],
    }


# =============================================================================
# Dataset 2: Pathfinder 2e
# =============================================================================


def _pf2e_record(doc: dict) -> dict:
    url = str(doc.get("url", ""))
    if url.startswith("/"):
        page_url = "https://2e.aonprd.com" + url
    else:
        page_url = url
    markdown = str(doc.get("markdown", "") or "")
    # Plain-text description (links stripped); the raw markdown stays in search_document.
    description = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", markdown)
    description = re.sub(r"<[^>]+>", " ", description)
    description = " ".join(description.split())[:4000]

    doc_id = str(doc.get("id", ""))
    id_num = re.sub(r"\D", "", doc_id) or doc_id or "0"
    return {
        "name": doc.get("name") or f"creature-{id_num}",
        "source": PF2E_SOURCE_LABEL,
        "page_url": page_url,
        "anchor": "",
        "extracted_at": utc_now(),
        "stat_block": {
            "search_document": doc,
            "stat_block": {},
            "level": doc.get("level"),
            "name": doc.get("name"),
        },
        "description": description,
        "metadata": {
            "aon_id": doc.get("id"),
            "source_book": doc.get("primary_source"),
            "rarity": doc.get("rarity"),
        },
    }


def scrape_pf2e(output_dir: Path, cache_dir: Path, http: Http,
                page_size: int = 500, limit: int | None = None,
                overwrite: bool = False) -> dict:
    print("[pf2e] Querying Archives of Nethys Elasticsearch ...")
    all_docs: list[dict] = []
    offset = 0
    total: int | None = None

    while total is None or offset < total:
        cache_name = f"search_{offset}_{page_size}"
        body = {
            "query": {"query_string": {"query": AON_QUERY}},
            "from": offset,
            "size": page_size,
            "sort": [{"name.keyword": "asc"}],
            "_source": AON_SOURCE_FIELDS,
        }
        payload = http.post_json_cached(AON_SEARCH_URL, body, "pf2e", cache_name)
        if payload is None:
            break

        hits = payload.get("hits", {})
        if total is None:
            total = int(hits.get("total", {}).get("value", 0))
            print(f"[pf2e] Search reports {total} creatures (NPCs included)")
        batch = [hit["_source"] for hit in hits.get("hits", []) if "_source" in hit]
        if not batch:
            break
        all_docs.extend(batch)
        offset += len(batch)
        if limit is not None and len(all_docs) >= limit:
            break

    monster_docs = [
        doc for doc in all_docs
        if "/Monsters.aspx" in str(doc.get("url", "")) and doc.get("npc") is not True
    ]
    skipped = len(all_docs) - len(monster_docs)
    if skipped:
        print(f"[pf2e] Filtered out {skipped} NPC entries")
    if limit is not None:
        monster_docs = monster_docs[:limit]

    records = [_pf2e_record(doc) for doc in monster_docs]

    out_dir = output_dir / "pf2e"
    prepare_output_dir(out_dir, overwrite)
    for record in records:
        id_num = re.sub(r"\D", "", str(record["metadata"].get("aon_id", ""))) or "0"
        slug = "pf2e_" + normalize_slug(record["name"]) + "_" + id_num
        write_json(out_dir / f"{slug}.json", record)
    write_json(out_dir / "manifest.json", {
        "count": len(records),
        "sources": [PF2E_SOURCE_LABEL],
        "generated_at": utc_now(),
        "split": False,
    })

    print(f"[pf2e] Wrote {len(records)} monsters -> {out_dir}")
    return {"count": len(records), "skipped_npcs": skipped, "records": records}


# =============================================================================
# Dataset 3: human-reviewed equivalences
# =============================================================================


def load_export_records(directory: Path) -> list[dict]:
    """Load records from an already-exported dataset folder."""
    if not directory.is_dir():
        return []
    records: list[dict] = []
    for path in sorted(directory.glob("*.json")):
        if path.name == "manifest.json":
            continue
        try:
            records.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return records


def export_equivalences(
    output_dir: Path,
    dnd_records: list[dict] | None = None,
    pf2e_records: list[dict] | None = None,
    *,
    overwrite: bool = False,
) -> dict | None:
    """Write the hardcoded, human-approved D&D -> PF2e mapping."""
    if dnd_records is None:
        dnd_records = load_export_records(output_dir / "dnd35_expanded")
    if pf2e_records is None:
        pf2e_records = load_export_records(output_dir / "pf2e")

    dnd_by_name = {rec.get("name"): rec for rec in dnd_records if rec.get("name")}
    pf2e_by_id: dict[str, dict] = {}
    for record in pf2e_records:
        record_id = str(
            record.get("stat_block", {}).get("search_document", {}).get("id", "")
        )
        if record_id:
            pf2e_by_id[record_id] = record

    entries: list[dict] = []
    missing: list[str] = []
    for dnd_name, pf2e_id in REVIEWED_EQUIVALENCES:
        dnd_record = dnd_by_name.get(dnd_name)
        pf2e_record = pf2e_by_id.get(str(pf2e_id))
        if dnd_record is None or pf2e_record is None:
            missing.append(f"{dnd_name} -> {pf2e_id}")

        dnd_file = None
        if dnd_record is not None:
            dnd_file = "dnd35_expanded/dnd35_" + normalize_slug(dnd_record["name"]) + ".json"

        pf2e_file = None
        pf2e_name = None
        pf2e_url = None
        if pf2e_record is not None:
            pf2e_name = pf2e_record.get("name")
            pf2e_url = pf2e_record.get("page_url")
            doc = pf2e_record.get("stat_block", {}).get("search_document", {})
            aon_id = pf2e_record.get("metadata", {}).get("aon_id", doc.get("id"))
            id_num = re.sub(r"\D", "", str(aon_id)) or "0"
            pf2e_file = "pf2e/pf2e_" + normalize_slug(pf2e_record["name"]) + "_" + id_num + ".json"

        entries.append({
            "dnd_name": dnd_name,
            "dnd_url": (dnd_record or {}).get("page_url"),
            "dnd_file": dnd_file,
            "pf2e_name": pf2e_name,
            "pf2e_id": pf2e_id,
            "pf2e_url": pf2e_url,
            "pf2e_file": pf2e_file,
        })

    out_dir = output_dir / "equivalences"
    prepare_output_dir(out_dir, overwrite)
    write_json(out_dir / "identical.json", entries)
    write_json(out_dir / "manifest.json", {
        "count": len(entries),
        "generated_at": utc_now(),
        "reviewed": True,
    })

    print(f"[equivalences] Wrote {len(entries)} reviewed mappings -> {out_dir}")
    if missing:
        print(f"[equivalences] WARNING: {len(missing)} mappings could not resolve raw records")
    return {"count": len(entries), "missing": len(missing)}


# =============================================================================
# CLI
# =============================================================================


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Scrape D&D 3.5e (split variants) and Pathfinder 2e SRD monsters "
                    "into a single shareable dataset."
    )
    parser.add_argument("--source", choices=["all", "dnd35", "pf2e"], default="all")
    parser.add_argument("--output-dir", default="./monster_data/full_dataset",
                        help="Dedicated export folder (default ./monster_data/full_dataset)")
    parser.add_argument("--cache-dir", default="./monster_cache")
    parser.add_argument("--overwrite", action="store_true",
                        help="Replace an existing export in the output folder")
    parser.add_argument("--page-size", type=int, default=500,
                        help="AoN Elasticsearch page size (default 500)")
    parser.add_argument("--limit", type=int, default=None,
                        help="Smoke test: only the first N pages/monsters")
    parser.add_argument("--no-cache", action="store_true",
                        help="Ignore cached HTML/JSON and re-download")
    parser.add_argument("--parse-only", action="store_true",
                        help="Rebuild from cache without any network requests")
    parser.add_argument("--delay", type=float, default=0.15,
                        help="Base polite delay between requests (seconds)")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    cache_dir = Path(args.cache_dir)

    # Never write over the pipeline datasets. A dedicated subfolder is required.
    protected = {
        (Path.cwd() / "monster_data").resolve(),
        (Path.cwd() / "monster_data" / "dnd35").resolve(),
        (Path.cwd() / "monster_data" / "dnd35_expanded").resolve(),
        (Path.cwd() / "monster_data" / "pf2e").resolve(),
    }
    resolved_out = output_dir.resolve()
    if resolved_out in protected:
        parser.error(
            f"refusing to write into {resolved_out} (would clobber existing pipeline "
            "data); use a dedicated subfolder such as ./monster_data/full_dataset"
        )

    sources = ["dnd35", "pf2e"] if args.source == "all" else [args.source]

    # Fail before scraping if an old export is present and not being replaced.
    if not args.overwrite:
        targets: list[Path] = [output_dir / "equivalences"]
        if "dnd35" in sources:
            targets += [output_dir / "dnd35", output_dir / "dnd35_expanded"]
        if "pf2e" in sources:
            targets += [output_dir / "pf2e"]
        for target in targets:
            if target.is_dir() and any(target.glob("*.json")):
                parser.error(
                    f"{target} already contains an export; pass --overwrite to replace it"
                )

    output_dir.mkdir(parents=True, exist_ok=True)

    http = Http(
        cache_dir,
        delay=args.delay,
        use_cache=not args.no_cache,
        parse_only=args.parse_only,
    )

    print("=" * 68)
    print("Full SRD export  |  D&D 3.5e (split) + Pathfinder 2e")
    print(f"Output: {output_dir}")
    print("=" * 68)

    summary: dict[str, dict] = {}
    exit_code = 0

    for source in sources:
        try:
            if source == "dnd35":
                summary["dnd35"] = scrape_dnd35(
                    output_dir, cache_dir, http,
                    limit=args.limit, overwrite=args.overwrite,
                )
            elif source == "pf2e":
                summary["pf2e"] = scrape_pf2e(
                    output_dir, cache_dir, http,
                    page_size=max(1, args.page_size), limit=args.limit,
                    overwrite=args.overwrite,
                )
        except Exception as exc:  # noqa: BLE001
            print(f"[{source}] ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
            exit_code = 1

    try:
        summary["equivalences"] = export_equivalences(
            output_dir,
            summary.get("dnd35", {}).get("expanded_records"),
            summary.get("pf2e", {}).get("records"),
            overwrite=args.overwrite,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[equivalences] ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        exit_code = 1

    print("\n" + "=" * 68)
    print("Summary")
    print("=" * 68)
    if "dnd35" in summary:
        s = summary["dnd35"]
        print(f"  D&D 3.5e raw:      {s['raw']:>5}  -> {output_dir / 'dnd35'}")
        print(f"  D&D 3.5e expanded: {s['expanded']:>5}  -> {output_dir / 'dnd35_expanded'}")
        print(f"    new variants: {s['new_variants']}, merged columns: {s['merged_columns']}")
    if "pf2e" in summary:
        s = summary["pf2e"]
        print(f"  Pathfinder 2e:     {s['count']:>5}  -> {output_dir / 'pf2e'}")
        print(f"    NPCs filtered: {s['skipped_npcs']}")
    if summary.get("equivalences"):
        s = summary["equivalences"]
        print(f"  Equivalences:      {s['count']:>5}  -> {output_dir / 'equivalences'}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
