"""Liest die Dateien in eval/ (rubric.yaml, variants.yaml, criteria.yaml).

Wer testet und validiert, aendert nur diese Dateien, nicht den Code (siehe eval/README.md).
"""
import copy
import hashlib
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent  # llm_transform/
EVAL_DIR = ROOT / "eval"
FILES = ("rubric.yaml", "variants.yaml", "criteria.yaml")

# Diese Schluessel darf eine Variante unter "set" ueberschreiben.
ALLOWED_OVERRIDES = {"strategy", "max_tries", "anonymize", "use_candidates", "model"}


def _load(name):
    return yaml.safe_load((EVAL_DIR / name).read_text(encoding="utf-8"))


def load_rubric():
    return _load("rubric.yaml")


def load_variants():
    return _load("variants.yaml")["variants"]


def load_criteria():
    return _load("criteria.yaml")


def questions():
    """{frage: [erlaubte Werte]} in der Reihenfolge der Rubrik."""
    return {q: [v.lower() for v in spec["values"]] for q, spec in load_rubric()["questions"].items()}


def eval_hash():
    """Kurzer Hash der drei Dateien; wird in jeden Log-Eintrag geschrieben (Nachvollziehbarkeit)."""
    h = hashlib.sha256()
    for name in FILES:
        h.update((EVAL_DIR / name).read_bytes())
    return h.hexdigest()[:12]


def apply_variant(cfg, name):
    """Kopie von cfg mit den Ueberschreibungen der Variante `name`."""
    variants = load_variants()
    if name not in variants:
        sys.exit(f"Unbekannte Variante '{name}'. Verfuegbar: {', '.join(variants)}")
    v = variants[name]
    if not v.get("enabled", True):
        sys.exit(f"Variante '{name}' ist in eval/variants.yaml auf enabled: false (noch nicht umgesetzt).")
    out = copy.deepcopy(cfg)
    for key, value in (v.get("set") or {}).items():
        if key not in ALLOWED_OVERRIDES:
            sys.exit(f"Variante '{name}': unbekannter Schluessel '{key}'. Erlaubt: {sorted(ALLOWED_OVERRIDES)}")
        if key == "model":
            out["model"]["name"] = value
        else:
            out["pipeline"][key] = value
    return out


def render_rubric_md():
    r = load_rubric()
    lines = [
        "# Bewertungsrubrik (Kategorie 3)",
        "",
        "<!-- Automatisch erzeugt aus eval/rubric.yaml. Nicht von Hand aendern. -->",
        "",
        r["intro"].strip(),
        "",
        "| Spalte | Frage | Werte |",
        "|---|---|---|",
    ]
    for q, spec in r["questions"].items():
        lines.append(f"| {q} | {' '.join(str(spec['text']).split())} | {' / '.join(spec['values'])} |")
    lines += ["", r["footer"].strip(), ""]
    return "\n".join(lines)
