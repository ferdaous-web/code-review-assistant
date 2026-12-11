"""Évaluation par niveaux de difficulté (dossiers tests/niveau*/).

Chaque dossier contient des fichiers Python et un expected.json qui liste les bugs.

Usage :
    python evaluate.py --no-llm           # analyse statique seule
    python evaluate.py                    # statique + LLM + hybride
    python evaluate.py --level niveau3    # un seul niveau
    python evaluate.py --detail           # bug par bug : qui l'a trouvé ?
"""
import argparse
import json
import sys
from pathlib import Path

from llm_review import review_with_llm
from report import merge
from static_analysis import run_static

TESTS = Path("tests")
TOLERANCE = 1  # écart de ligne accepté entre la remarque et le bug attendu


def fake_diff(path: str, code: str) -> str:
    """Présente tout le fichier comme 'ajouté', au format diff attendu."""
    lines = code.splitlines()
    body = "\n".join("+" + line for line in lines)
    return (f"diff --git a/{path} b/{path}\n+++ b/{path}\n"
            f"@@ -0,0 +1,{len(lines)} @@\n{body}\n")


def near(issue_line: int, bug_line: int) -> bool:
    return abs(issue_line - bug_line) <= TOLERANCE


def load_levels(only: str | None) -> list[tuple[Path, dict]]:
    levels = []
    for folder in sorted(TESTS.glob("niveau*")):
        expected_file = folder / "expected.json"
        if expected_file.exists() and (only is None or only in folder.name):
            levels.append((folder, json.loads(expected_file.read_text(encoding="utf-8"))))
    return levels


def counts(issues_by_file: dict, expected: dict) -> list[int]:
    """[remarques, remarques pertinentes, bugs trouvés, bugs attendus]"""
    n_issues = good = found = total = 0
    for name, bugs in expected.items():
        issues = issues_by_file.get(name, [])
        n_issues += len(issues)
        good += sum(any(near(i["line"], b["line"]) for b in bugs) for i in issues)
        found += sum(any(near(i["line"], b["line"]) for i in issues) for b in bugs)
        total += len(bugs)
    return [n_issues, good, found, total]


def rates(c: list[int]) -> tuple[float, float, float]:
    n_issues, good, found, total = c
    precision = good / n_issues if n_issues else 0.0
    recall = found / total if total else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def print_table(title: str, results: dict) -> None:
    print(f"\n=== {title} ===")
    print(f"{'Configuration':<16}{'Remarques':>10}{'Bugs':>8}{'Précision':>11}"
          f"{'Rappel':>8}{'F1':>7}")
    for config, c in results.items():
        p, r, f1 = rates(c)
        print(f"{config:<16}{c[0]:>10}{str(c[2]) + '/' + str(c[3]):>8}"
              f"{p:>11.2f}{r:>8.2f}{f1:>7.2f}")


def print_detail(configs: dict, expected: dict) -> None:
    print(f"\n  {'Bug':<44}" + "".join(f"{c:>16}" for c in configs))
    for name, bugs in expected.items():
        for bug in bugs:
            label = f"{name}:{bug['line']} {bug.get('description', '')}"[:43]
            row = ""
            for by_file in configs.values():
                hit = any(near(i["line"], bug["line"]) for i in by_file.get(name, []))
                row += f"{'oui' if hit else 'NON':>16}"
            print(f"  {label:<44}{row}")


def run_level(folder: Path, expected: dict, use_llm: bool) -> dict:
    static, llm = {}, {}
    for name in expected:
        path = str(folder / name)
        code = (folder / name).read_text(encoding="utf-8")
        all_lines = set(range(1, len(code.splitlines()) + 1))
        static[name] = merge(run_static(path, all_lines))
        if use_llm:
            try:
                llm[name] = merge(review_with_llm(path, fake_diff(path, code)))
            except Exception as error:
                sys.exit(f"\n[!] Échec du LLM sur {name} :\n{error}")
        print(f"  analysé : {folder.name}/{name}")
    configs = {"statique seule": static}
    if use_llm:
        configs["LLM seul"] = llm
        configs["hybride"] = {n: merge(static[n] + llm[n]) for n in expected}
    return configs


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-llm", action="store_true")
    parser.add_argument("--level", help="ne lancer que les niveaux dont le nom contient ce texte")
    parser.add_argument("--detail", action="store_true", help="résultat bug par bug")
    args = parser.parse_args()

    levels = load_levels(args.level)
    if not levels:
        sys.exit("Aucun dossier tests/niveau*/ avec expected.json trouvé.")

    totals: dict[str, list[int]] = {}
    for folder, expected in levels:
        n_bugs = sum(len(v) for v in expected.values())
        configs = run_level(folder, expected, not args.no_llm)
        results = {cfg: counts(by_file, expected) for cfg, by_file in configs.items()}
        print_table(f"{folder.name} ({len(expected)} fichiers, {n_bugs} bugs)", results)
        if args.detail:
            print_detail(configs, expected)
        for cfg, c in results.items():
            totals[cfg] = [a + b for a, b in zip(totals.get(cfg, [0] * 4), c)]

    if len(levels) > 1:
        print_table("TOTAL (tous niveaux)", totals)


if __name__ == "__main__":
    main()