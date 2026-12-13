"""Smoke-Test fuer S0: prueft die Kette Config -> Ollama -> Modell -> JSON-Schema.

Aufruf (aus dem Repo-Root, mit aktivierter .venv):
    python llm_transform/src/smoke_test.py
    python llm_transform/src/smoke_test.py --model llama3:8b

Der Test ist absichtlich klein und aendert nichts. Er prueft:
  1. config.yaml ist lesbar
  2. Ollama-Server erreichbar (Version)
  3. Modell ist installiert (Digest fuer die Logs)
  4. Modell antwortet mit `format` = JSON-Schema
  5. Antwort besteht die Validierung mit jsonschema
  6. Modell laeuft auf der GPU (nicht nur im RAM)

Exit-Code 0 = alles ok, 1 = mindestens ein Check fehlgeschlagen.
"""

import argparse
import json
import sys
import time
from pathlib import Path

import requests
import yaml
from jsonschema import Draft7Validator

ROOT = Path(__file__).resolve().parent.parent  # .../llm_transform

# Mini-Schema, nur fuer den Test. Das echte Schema entsteht in S2.
TEST_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["mapped", "unmappable"]},
        "summary": {"type": "string", "minLength": 1},
    },
    "required": ["status", "summary"],
    "additionalProperties": False,
}

TEST_PROMPT = (
    "Return a JSON object. Set status to 'mapped'. "
    "Set summary to one short sentence describing what a claw attack is."
)

results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"[{'OK' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""))
    return ok


def main():
    parser = argparse.ArgumentParser(description="S0 smoke test")
    parser.add_argument("--model", help="Modellname ueberschreiben (Default: config.yaml)")
    parser.add_argument("--config", default=str(ROOT / "config.yaml"))
    args = parser.parse_args()

    # 1. Config lesen
    try:
        with open(args.config, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
        model = args.model or cfg["model"]["name"]
        host = cfg["model"]["host"].rstrip("/")
        options = dict(cfg["model"].get("options", {}))
        check("config.yaml gelesen", True, f"model={model}, host={host}")
    except Exception as exc:
        check("config.yaml gelesen", False, repr(exc))
        return 1

    # 2. Server erreichbar
    try:
        version = requests.get(f"{host}/api/version", timeout=10).json()["version"]
        check("Ollama erreichbar", True, f"version={version}")
    except Exception as exc:
        check("Ollama erreichbar", False, f"{repr(exc)} (laeuft der Dienst? `ollama serve`)")
        return 1

    # 3. Modell installiert, Digest auslesen
    try:
        tags = requests.get(f"{host}/api/tags", timeout=10).json().get("models", [])
        match = [m for m in tags if m.get("name") == model or m.get("model") == model]
        if match:
            digest = match[0].get("digest", "?")
            size_gb = match[0].get("size", 0) / 1e9
            check("Modell installiert", True, f"digest={digest[:12]}, {size_gb:.1f} GB")
        else:
            installed = ", ".join(m.get("name", "?") for m in tags) or "keine"
            check("Modell installiert", False, f"'{model}' fehlt. Installiert: {installed}")
            return 1
    except Exception as exc:
        check("Modell installiert", False, repr(exc))
        return 1

    # 4. Chat mit JSON-Schema
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": TEST_PROMPT}],
        "stream": False,
        "format": TEST_SCHEMA,
        "options": options,
    }
    try:
        start = time.time()
        resp = requests.post(f"{host}/api/chat", json=payload, timeout=300)
        resp.raise_for_status()
        data = resp.json()
        seconds = time.time() - start
        content = data["message"]["content"]
        check("Chat-Antwort erhalten", True, f"{seconds:.1f} s, {data.get('eval_count', '?')} Tokens")
    except Exception as exc:
        check("Chat-Antwort erhalten", False, repr(exc))
        return 1

    # 5. JSON + Schema-Validierung
    try:
        parsed = json.loads(content)
        errors = [e.message for e in Draft7Validator(TEST_SCHEMA).iter_errors(parsed)]
        check("Antwort ist gueltiges JSON nach Schema", not errors, "; ".join(errors) or json.dumps(parsed, ensure_ascii=False))
    except Exception as exc:
        check("Antwort ist gueltiges JSON nach Schema", False, f"{repr(exc)} | Rohantwort: {content[:200]}")

    # 6. GPU-Nutzung (Modell ist nach dem Chat geladen)
    try:
        loaded = requests.get(f"{host}/api/ps", timeout=10).json().get("models", [])
        entry = [m for m in loaded if m.get("name") == model or m.get("model") == model]
        if entry:
            size = entry[0].get("size", 0)
            vram = entry[0].get("size_vram", 0)
            share = 100.0 * vram / size if size else 0.0
            check("Modell laeuft (GPU-Anteil)", vram > 0, f"{share:.0f} % im VRAM")
        else:
            check("Modell laeuft (GPU-Anteil)", False, "nicht in /api/ps gefunden")
    except Exception as exc:
        check("Modell laeuft (GPU-Anteil)", False, repr(exc))

    print()
    print("Ergebnis:", "alle Checks bestanden" if all(results) else "mindestens ein Check fehlgeschlagen")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
