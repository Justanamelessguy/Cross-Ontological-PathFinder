"""S6: Aufruf mit optionaler Reparatur.

BASIS:       max_tries=0 -> genau ein Aufruf, bei Fehlern "validation_failed".
ERWEITERUNG: max_tries=2 -> Fehlerliste geht zurueck an das LLM (Grund: misst,
             wie viel ein Validator-Feedback bringt, siehe Ablation S10).

post (optional): Funktion parsed -> parsed, die VOR der Validierung laeuft
(z. B. Ersetzen durch einen Bibliothekseintrag bei use_candidates).
"""
from model import call_model
from validate import validate


def repair_message(errors):
    lines = "\n".join(f"- {e}" for e in errors)
    return (
        "Your previous answer has these problems:\n"
        f"{lines}\n\n"
        "Return the corrected JSON object only. Fix only these problems. "
        "Remember: no balance numbers (dice, DC, durations, amounts); "
        "use [[ID]] placeholders and slots."
    )


def generate_validated(messages, schema, cfg, max_tries=0, model=None, post=None):
    """Rueckgabe: {"status": ok | validation_failed | model_error,
                   "parsed": dict|None, "attempts": [...]}

    attempts: je Versuch try, result (aus call_model), parsed (nach post), errors, warnings.
    """
    attempts = []
    msgs = list(messages)
    for i in range(max_tries + 1):
        res = call_model(msgs, schema, cfg, model)
        parsed = None
        if res["ok"]:
            parsed = post(res["parsed"]) if post else res["parsed"]
            v = validate(parsed, schema)
        else:
            v = {"errors": [f"model:{res['error']}"], "warnings": []}
        attempts.append(
            {"try": i, "result": res, "parsed": parsed, "errors": v["errors"], "warnings": v["warnings"]}
        )

        if not v["errors"]:
            return {"status": "ok", "parsed": parsed, "attempts": attempts}
        if res["raw"] is None:  # Verbindungs-/Modellfehler: Feedback-Wiederholung sinnlos
            return {"status": "model_error", "parsed": None, "attempts": attempts}
        if i < max_tries:
            msgs = list(messages) + [
                {"role": "assistant", "content": res["raw"]},
                {"role": "user", "content": repair_message(v["errors"])},
            ]
    return {"status": "validation_failed", "parsed": attempts[-1]["parsed"], "attempts": attempts}
