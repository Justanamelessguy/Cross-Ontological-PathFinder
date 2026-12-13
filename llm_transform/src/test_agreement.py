"""S8-Test: prueft die kappa-Formel an von Hand gerechneten Beispielen.

Aufruf (Repo-Root):  .\\.venv\\Scripts\\python.exe llm_transform\\src\\test_agreement.py
"""
import sys

from agreement import cohen_kappa

failed = 0


def check(name, got, expected):
    global failed
    ok = (got is None and expected is None) or (
        got is not None and expected is not None and abs(got - expected) < 1e-9
    )
    failed += not ok
    print(f"[{'OK' if ok else 'FEHLER'}] {name}: {got}")


# po=0.75, pe=0.5*0.25+0.5*0.75=0.5 -> kappa=0.5
check("teilweise Uebereinstimmung", cohen_kappa(list("jjnn"), list("jnnn"))[0], 0.5)
check("perfekte Uebereinstimmung", cohen_kappa(list("jjnn"), list("jjnn"))[0], 1.0)
check("immer dasselbe Label -> nicht definiert", cohen_kappa(list("jjjj"), list("jjjj"))[0], None)
check("komplett gegensaetzlich", cohen_kappa(list("jjnn"), list("nnjj"))[0], -1.0)
sys.exit(1 if failed else 0)
