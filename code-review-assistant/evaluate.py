"""Évaluation : précision et rappel sur le jeu de test (tests/).

Usage :
    python evaluate.py --no-llm     # analyse statique seule
    python evaluate.py              # statique + LLM + hybride (clé API requise)
"""
import argparse
import json
from pathlib import Path

from llm_review import review_with_llm
from report import merge
from static_analysis import run_static

SAMPLES = Path("tests/samples")
EXPECTED = Path("tests/expected.json")
TOLERANCE = 1  # écart de ligne accepté entre la remarque et le bug attendu


def fake_diff(path: str, code: str) -> str:
    """Présente tout le fichier comme 'ajouté', au format diff attendu."""
    lines = code.splitlines()
    body = "\n".join("+" + line for line in lines)
    return (f"diff --git a/{path} b/{path}\n+++ b/{path}\n"
            f"@@ -0,0 +1,{len(lines)} @@\n{body}\n")


def score(issues_by_file: dict, expected: dict) -> dict:
    total_expected = sum(len(v) for v in expected.values())
    total_issues = good_issues = found = 0
    for name, bugs in expected.items():
        issues = issues_by_file.get(name, [])
        total_issues += len(issues)
        good_issues += sum(
            any(abs(i["line"] - b["line"]) <= TOLERANCE for b in bugs)
            for i in issues)
        found += sum(
            any(abs(i["line"] - b["line"]) <= TOLERANCE for i in issues)
            for b in bugs)
    precision = good_issues / total_issues if total_issues else 0.0
    recall = found / total_expected if total_expected else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"remarques": total_issues, "bugs trouvés": f"{found}/{total_expected}",
            "précision": precision, "rappel": recall, "F1": f1}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-llm", action="store_true")
    args = parser.parse_args()

    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    static, llm = {}, {}
    for name in expected:
        path = str(SAMPLES / name)
        code = (SAMPLES / name).read_text(encoding="utf-8")
        all_lines = set(range(1, len(code.splitlines()) + 1))
        static[name] = run_static(path, all_lines)
        if not args.no_llm:
            llm[name] = review_with_llm(path, fake_diff(path, code))
        print(f"  analysé : {name}")

    results = {"statique seule": score({n: merge(v) for n, v in static.items()}, expected)}
    if not args.no_llm:
        results["LLM seul"] = score({n: merge(v) for n, v in llm.items()}, expected)
        hybrid = {n: merge(static[n] + llm[n]) for n in expected}
        results["hybride"] = score(hybrid, expected)

    print(f"\n{'Configuration':<16}{'Remarques':>10}{'Bugs':>8}{'Précision':>11}"
          f"{'Rappel':>8}{'F1':>7}")
    for config, r in results.items():
        print(f"{config:<16}{r['remarques']:>10}{r['bugs trouvés']:>8}"
              f"{r['précision']:>11.2f}{r['rappel']:>8.2f}{r['F1']:>7.2f}")


if __name__ == "__main__":
    main()