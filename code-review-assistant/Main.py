"""Assistant intelligent de revue de code - prototype CLI.

Usage :
    python main.py --base main
    python main.py --base HEAD~1 --no-llm
    python main.py --base origin/main --markdown review.md   # pour la CI
"""
import argparse
import os
import subprocess
import sys

from llm_review import review_with_llm
from report import merge, print_report, to_markdown
from static_analysis import changed_lines, run_static, split_diff_by_file

# On ignore l'environnement virtuel et les fichiers de test volontairement bugués
EXCLUDES = [":(exclude)venv", ":(exclude).venv", ":(exclude)tests/samples"]


def get_diff(base: str) -> str:
    result = subprocess.run(["git", "diff", base, "-U3", "--", "*.py", *EXCLUDES],
                            capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"Erreur git : {result.stderr.strip()}")
    return result.stdout


def write_markdown(path: str | None, text: str) -> None:
    if path:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)


def main() -> None:
    parser = argparse.ArgumentParser(description="Revue de code automatique")
    parser.add_argument("--base", default="HEAD~1", help="référence de comparaison")
    parser.add_argument("--no-llm", action="store_true", help="sans appel au LLM")
    parser.add_argument("--markdown", metavar="FICHIER",
                        help="écrit aussi le rapport en Markdown")
    args = parser.parse_args()

    use_llm = not args.no_llm and bool(os.environ.get("ANTHROPIC_API_KEY"))
    if not args.no_llm and not use_llm:
        print("[!] ANTHROPIC_API_KEY absente : analyse statique seule.")

    diff = get_diff(args.base)
    if not diff.strip():
        print("Aucun changement Python à analyser.")
        write_markdown(args.markdown,
                       "## 🤖 Revue de code automatique\n\nAucun changement Python à analyser.")
        return

    all_issues = []
    for path, file_diff in split_diff_by_file(diff).items():
        print(f"Analyse de {path} ...")
        all_issues += run_static(path, changed_lines(file_diff))
        if use_llm:
            try:
                all_issues += review_with_llm(path, file_diff)
            except Exception as error:  # crédit insuffisant, réseau, etc.
                print(f"[!] LLM indisponible pour {path} : {error}")

    final = merge(all_issues)
    print_report(final)
    write_markdown(args.markdown, to_markdown(final))


if __name__ == "__main__":
    main()