"""S5: Modell-Adapter fuer Ollama.

Alles Ollama-Spezifische steht NUR hier. Ein anderes Modell oder eine andere API
(ERWEITERUNG) bedeutet: call_model() ersetzen, Rueckgabeformat beibehalten.

Test mit einem echten Fall (Repo-Root), case_id ist Pflicht:
  .\\.venv\\Scripts\\python.exe llm_transform\\src\\model.py troll-01
"""
import argparse
import json
import sys
import time
from functools import lru_cache
from pathlib import Path

import requests

from context import build_context, load_config
from prompts import build_messages, prompt_hash

ROOT = Path(__file__).resolve().parent.parent  # llm_transform/
DEFAULT_NUM_PREDICT = 1024  # Obergrenze Ausgabe-Tokens; verhindert endloses Generieren


# @lru_cache: Ergebnis wird gemerkt, weitere Aufrufe machen keine HTTP-Anfrage mehr.
@lru_cache(maxsize=None)
def _ollama_version(host):
    """Ollama-Version fuers Log."""
    return requests.get(f"{host}/api/version", timeout=10).json().get("version", "?")


@lru_cache(maxsize=None)
def _model_digest(host, model):
    """Digest (Pruefsumme) des Modells fuers Log. None = nicht installiert."""
    tags = requests.get(f"{host}/api/tags", timeout=10).json().get("models", [])
    for m in tags:
        if m.get("name") == model or m.get("model") == model:
            return m.get("digest", "?")
    return None


def call_model(messages, schema, cfg, model=None):
    """Ein Aufruf gegen Ollama /api/chat mit format=<Schema>.

    Gibt IMMER ein Dict zurueck (wirft nicht):
      ok, error, raw, parsed, model, digest, ollama_version, options,
      seconds, prompt_tokens, output_tokens, done_reason, flags
    """
    host = cfg["model"]["host"].rstrip("/")
    model = model or cfg["model"]["name"]
    options = dict(cfg["model"].get("options", {}))
    options.setdefault("num_predict", DEFAULT_NUM_PREDICT)

    result = {
        "ok": False, "error": None, "raw": None, "parsed": None,
        "model": model, "digest": None, "ollama_version": None,
        "options": options, "seconds": None, "prompt_tokens": None,
        "output_tokens": None, "done_reason": None, "flags": [],
    }
    try:
        result["ollama_version"] = _ollama_version(host)
        result["digest"] = _model_digest(host, model)
        if result["digest"] is None:
            result["error"] = f"Modell '{model}' ist nicht installiert"
            return result

        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
            "format": schema,
            "options": options,
        }
        # qwen3.5+ thinking mode can leak into content / truncate JSON; allow disabling via config.
        think = cfg.get("model", {}).get("think")
        if think is None:
            think = options.pop("think", None)
        else:
            options.pop("think", None)
        if think is not None:
            payload["think"] = think
        start = time.time()
        resp = requests.post(f"{host}/api/chat", json=payload, timeout=600)
        resp.raise_for_status()
        data = resp.json()
        result["seconds"] = round(time.time() - start, 2)
        result["raw"] = data["message"]["content"]
        result["prompt_tokens"] = data.get("prompt_eval_count")
        result["output_tokens"] = data.get("eval_count")
        result["done_reason"] = data.get("done_reason")
    except Exception as exc:
        result["error"] = repr(exc)
        return result

    # Ollama kuerzt zu lange Prompts still -> sichtbar machen
    if (result["prompt_tokens"] or 0) >= options.get("num_ctx", 0) - 8:
        result["flags"].append("context_maybe_truncated")
    if result["done_reason"] == "length":
        result["flags"].append("output_cut_off")

    try:
        result["parsed"] = json.loads(result["raw"])
        result["ok"] = True
    except json.JSONDecodeError as exc:
        result["error"] = f"keine gueltige JSON-Antwort: {exc}"
    return result


def main():
    parser = argparse.ArgumentParser(description="S5: einen Fall durch das Modell schicken")
    parser.add_argument("case_id", help="z. B. troll-01 (siehe cases.csv)")
    args = parser.parse_args()

    cfg = load_config()
    schema = json.loads((ROOT / cfg["paths"]["schema"]).read_text(encoding="utf-8"))
    cases = [
        json.loads(line)
        for line in (ROOT / cfg["paths"]["cases_extracted"]).read_text(encoding="utf-8").splitlines()
    ]
    by_id = {c["case_id"]: c for c in cases}
    if args.case_id not in by_id:
        sys.exit(f"Unbekannter Fall '{args.case_id}'. Verfuegbar: {', '.join(by_id)}")
    case = by_id[args.case_id]

    ctx, _ = build_context(case, anonymize=cfg["pipeline"]["anonymize"])
    msgs = build_messages(ctx, schema, cfg["pipeline"]["strategy"])
    res = call_model(msgs, schema, cfg)

    print(
        f"Fall: {args.case_id} | Modell: {res['model']} ({(res['digest'] or '?')[:12]}) "
        f"| Prompt {res['prompt_tokens']} Tokens | {res['seconds']} s "
        f"| prompt_hash={prompt_hash(msgs)}"
    )
    if res["flags"]:
        print("Flags:", res["flags"])
    if not res["ok"]:
        print("FEHLER:", res["error"])
        print("Rohantwort:", (res["raw"] or "")[:500])
        sys.exit(1)
    print(json.dumps(res["parsed"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
