"""S4: Prompt-Builder.

BASIS:       zero_shot (Systemanweisung + ein Fall, keine Beispiele).
ERWEITERUNG: few_shot (+ gesloeste Beispiele), few_shot_rules (+ PF2e-Regelkarte),
             candidates (use_candidates: Liste der Bibliotheksfaehigkeiten im System-Prompt).
             Daten dafuer liegen in library/ (siehe library/README.md), Texte in prompts/.

Leckageschutz: Beispiele stammen nie vom Monster des aktuellen Falls und nie von test-Monstern
(exclude_monsters, siehe library.excluded_monsters).

Test (Repo-Root):  .\\.venv\\Scripts\\python.exe llm_transform\\src\\prompts.py
"""
import copy
import hashlib
import json
from pathlib import Path

from context import build_context, load_config, mask_name
from library import load_rules, select_examples

ROOT = Path(__file__).resolve().parent.parent  # llm_transform/


def _read(name):
    return (ROOT / "prompts" / name).read_text(encoding="utf-8")


def _schema_text(schema):
    return json.dumps(schema, ensure_ascii=False, indent=1)


def render_user(ctx):
    """Nutzer-Nachricht aus dem Kontext von S3 (immer gleich aufgebaut)."""
    lines = [
        "D&D 3.5 ability to convert:",
        f"Attribute: {ctx['source_attribute']}",
        f"Value: {ctx['source_value']}",
        "",
        "Creature stat block (D&D 3.5):",
    ]
    lines += [f"- {k}: {v}" for k, v in ctx["stat_block"].items()]
    lines += [
        "",
        "Description from the rules text ([MONSTER] stands for the creature):",
        ctx["description"],
    ]
    if ctx.get("extra"):  # ERWEITERUNG: PF2e-Level, Rolle, Benchmarks aus Teil 3
        lines += ["", "Additional PF2e context:", json.dumps(ctx["extra"], ensure_ascii=False)]
    lines += ["", "Convert only the ability named above."]
    return "\n".join(lines)


def _system(schema):
    return {"role": "system", "content": _read("system_zero_shot.txt").replace("{schema}", _schema_text(schema))}


def _example_messages(examples, schema, anonymize):
    """Beispiele als user/assistant-Paare. Der Monstername wird wie beim echten Fall maskiert."""
    has_candidate_id = "candidate_id" in schema["properties"]
    messages = []
    for e in examples:
        src = e["source"]

        def prep(text):
            return mask_name(text, e["monster"])[0] if anonymize else text

        ctx = {
            "source_attribute": src["attribute"],
            "source_value": prep(src["value"]),
            "stat_block": {k: prep(v) for k, v in src.get("stat_block", {}).items()},
            "description": prep(src["text"]),
        }
        answer = copy.deepcopy(e["answer"])
        if has_candidate_id:
            answer["candidate_id"] = "none"
        messages.append({"role": "user", "content": render_user(ctx)})
        messages.append({"role": "assistant", "content": json.dumps(answer, ensure_ascii=False)})
    return messages


def zero_shot(ctx, schema, exclude_monsters=(), anonymize=True):
    return [_system(schema), {"role": "user", "content": render_user(ctx)}]


def few_shot(ctx, schema, exclude_monsters=(), anonymize=True):
    examples = select_examples(exclude_monsters)
    return [_system(schema)] + _example_messages(examples, schema, anonymize) + [
        {"role": "user", "content": render_user(ctx)}
    ]


def few_shot_rules(ctx, schema, exclude_monsters=(), anonymize=True):
    msgs = few_shot(ctx, schema, exclude_monsters, anonymize)
    rules, _status = load_rules()
    msgs[0]["content"] += (
        "\n\nPF2e reference notes (use them when choosing action type, damage type and traits):\n" + rules
    )
    return msgs


STRATEGIES = {"zero_shot": zero_shot, "few_shot": few_shot, "few_shot_rules": few_shot_rules}


def candidates_block(candidates):
    lines = []
    for c in candidates:
        aka = f" (also: {', '.join(c['aliases'])})" if c.get("aliases") else ""
        lines.append(f"- {c['id']}: {c['name']} - {c['summary']}{aka}")
    return _read("candidates_addon.txt").replace("{candidates}", "\n".join(lines)).strip()


def build_messages(ctx, schema, strategy="zero_shot", exclude_monsters=(), anonymize=True, candidates=None):
    """candidates: Liste aus library.load_candidates() (use_candidates) oder None.
    schema muss dann schema_with_candidates(...) sein."""
    msgs = STRATEGIES[strategy](ctx, schema, exclude_monsters, anonymize)
    if candidates:
        msgs[0]["content"] += "\n\n" + candidates_block(candidates)
    return msgs


def prompt_hash(messages):
    """Kurzer Hash des kompletten Prompts fuers Run-Log (S7)."""
    raw = json.dumps(messages, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def main():
    cfg = load_config()
    anonymize = cfg["pipeline"]["anonymize"]
    strategy = cfg["pipeline"]["strategy"]
    schema = json.loads((ROOT / cfg["paths"]["schema"]).read_text(encoding="utf-8"))
    lines = (ROOT / cfg["paths"]["cases_extracted"]).read_text(encoding="utf-8").splitlines()

    first_msgs = None
    for line in lines:
        case = json.loads(line)
        ctx, _ = build_context(case, anonymize=anonymize)
        msgs = build_messages(ctx, schema, strategy, exclude_monsters={case["monster_id"]}, anonymize=anonymize)
        first_msgs = first_msgs or msgs
        chars = sum(len(m["content"]) for m in msgs)
        print(f"{case['case_id']:<14} hash={prompt_hash(msgs)} zeichen={chars} (~{chars // 4} Tokens)")

    print("\n--- Nutzer-Nachricht des ersten Falls ---")
    print(first_msgs[-1]["content"])


if __name__ == "__main__":
    main()
