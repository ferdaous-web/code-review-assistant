"""Analyse statique (flake8 + bandit) et utilitaires de lecture de diff."""
import json
import re
import subprocess

HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


# ---------- Partie 1 : lecture du diff ----------

def split_diff_by_file(diff: str) -> dict[str, str]:
    """Découpe un diff Git complet en {chemin_fichier: diff_du_fichier}."""
    files = {}
    for chunk in re.split(r"(?m)^diff --git ", diff):
        if not chunk.strip():
            continue
        match = re.search(r"^\+\+\+ b/(.+)$", chunk, re.M)
        if match:
            files[match.group(1)] = "diff --git " + chunk
    return files


def changed_lines(file_diff: str) -> set[int]:
    """Numéros des lignes ajoutées/modifiées (côté nouveau fichier)."""
    lines, current = set(), 0
    for line in file_diff.splitlines():
        hunk = HUNK_RE.match(line)
        if hunk:
            current = int(hunk.group(1))
        elif line.startswith("+") and not line.startswith("+++"):
            lines.add(current)
            current += 1
        elif not line.startswith("-"):
            current += 1
    return lines


# ---------- Partie 2 : analyse statique ----------

def run_flake8(path: str) -> list[dict]:
    out = subprocess.run(
        ["flake8", "--format=%(row)d|%(code)s|%(text)s", path],
        capture_output=True, text=True,
    ).stdout
    issues = []
    for row in out.splitlines():
        try:
            line, code, text = row.split("|", 2)
        except ValueError:
            continue
        severity = "important" if code.startswith(("F", "E9")) else "mineur"
        issues.append({"file": path, "line": int(line), "severity": severity,
                       "category": "style/bug", "message": f"[{code}] {text}",
                       "source": "flake8"})
    return issues


def run_bandit(path: str) -> list[dict]:
    out = subprocess.run(["bandit", "-f", "json", "-q", path],
                         capture_output=True, text=True).stdout
    try:
        results = json.loads(out).get("results", [])
    except json.JSONDecodeError:
        return []
    levels = {"HIGH": "critique", "MEDIUM": "important", "LOW": "mineur"}
    return [{"file": path, "line": r["line_number"],
             "severity": levels.get(r["issue_severity"], "mineur"),
             "category": "sécurité",
             "message": f"[{r['test_id']}] {r['issue_text']}",
             "source": "bandit"} for r in results]


def run_static(path: str, only_lines: set[int]) -> list[dict]:
    """Lance les outils sur un fichier et ne garde que les lignes modifiées."""
    issues = run_flake8(path) + run_bandit(path)
    return [i for i in issues if i["line"] in only_lines]