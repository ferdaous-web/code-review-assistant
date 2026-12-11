"""Revue de code par un LLM, avec deux fournisseurs possibles :

- ollama    : modèle local GRATUIT (aucun compte, aucune clé)
- anthropic : API Claude (clé + crédit nécessaires)

Choix du fournisseur : variable d'environnement LLM_PROVIDER ("ollama" ou "anthropic").
Par défaut : "ollama".
"""
import json
import os
import re
import urllib.error
import urllib.request

PROVIDER = os.environ.get("LLM_PROVIDER", "ollama").lower()

# --- Ollama (gratuit, local) ---
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5-coder:3b")

# --- Anthropic (payant) ---
ANTHROPIC_MODEL = os.environ.get("REVIEW_MODEL", "claude-sonnet-5-5")

HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")

SYSTEM_PROMPT = """Tu es un relecteur de code senior. Tu reçois les modifications d'un fichier.
Chaque ligne est au format :
   NUMERO | + code     (ligne ajoutée : à analyser)
   NUMERO |   code     (ligne de contexte : ne pas signaler)
          | - code     (ligne supprimée : ne pas signaler)

Analyse UNIQUEMENT les lignes ajoutées (+). Cherche notamment :
- division par len(...) ou par une variable pouvant valoir zéro (liste vide)
- argument par défaut mutable (def f(x=[]) ou x={})
- boucles imbriquées sur la même liste, appels répétés coûteux (complexité quadratique)
- requête SQL construite par concaténation ou f-string (injection SQL)
- mot de passe, clé ou secret écrit en dur
- eval(), exec(), subprocess avec shell=True
- except: nu ou except avec pass, fichier ouvert sans fermeture
- variables ou imports inutilisés, noms peu clairs

Règles :
- Ne signale que des problèmes réels, jamais de remarque vague.
- "line" doit être EXACTEMENT le NUMERO affiché devant la ligne concernée.
- Donne une correction concrète dans "suggestion".
- S'il n'y a rien à signaler, renvoie une liste vide.

Réponds UNIQUEMENT avec un tableau JSON, sans texte autour ni balises Markdown :
[{"line": int, "severity": "critique|important|mineur",
  "category": "bug|sécurité|performance|style",
  "message": "explication courte", "suggestion": "correction proposée"}]"""

OLLAMA_SUFFIX = """

Pour cette réponse, enveloppe le tableau dans un objet JSON : {"issues": [ ... ]}"""

SEVERITIES = {"critique", "important", "mineur"}


def llm_available() -> bool:
    """True si le fournisseur choisi est utilisable (clé présente pour Anthropic)."""
    if PROVIDER == "anthropic":
        return bool(os.environ.get("ANTHROPIC_API_KEY"))
    return True  # ollama : on suppose qu'il est lancé, l'erreur sera explicite sinon


def _call_anthropic(user_text: str) -> str:
    import anthropic  # import local : inutile si on utilise Ollama

    client = anthropic.Anthropic()
    response = client.messages.create(
        model=ANTHROPIC_MODEL, max_tokens=2000, system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_text}],
    )
    return "".join(b.text for b in response.content if b.type == "text")


def _call_ollama(user_text: str) -> str:
    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT + OLLAMA_SUFFIX},
            {"role": "user", "content": user_text},
        ],
    }
    request = urllib.request.Request(
        f"{OLLAMA_URL}/api/chat", data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            return json.loads(response.read())["message"]["content"]
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "ignore")
        try:
            detail = json.loads(detail).get("error", detail)
        except (json.JSONDecodeError, AttributeError):
            pass
        if error.code == 404:
            hint = f"Modèle introuvable. Installe-le : ollama pull {OLLAMA_MODEL}"
        else:
            hint = ("Ollama n'a pas pu exécuter le modèle (souvent : mémoire insuffisante). "
                    "Essaie un modèle plus petit : ollama pull qwen2.5-coder:1.5b puis "
                    '$env:OLLAMA_MODEL="qwen2.5-coder:1.5b"')
        raise RuntimeError(
            f"Ollama erreur {error.code} avec '{OLLAMA_MODEL}' : {detail}. {hint}") from error
    except urllib.error.URLError as error:
        raise RuntimeError(
            "Ollama est injoignable. Installe-le (https://ollama.com), "
            "lance-le, puis exécute : ollama pull " + OLLAMA_MODEL) from error


def parse_issues(text: str) -> list[dict]:
    """Lit la réponse du modèle (tableau ou objet {"issues": [...]}) de façon tolérante."""
    text = text.replace("```json", "").replace("```", "").strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return []
    if isinstance(data, dict):
        data = data.get("issues") or next(
            (v for v in data.values() if isinstance(v, list)), [])
    if not isinstance(data, list):
        return []

    issues = []
    for item in data:
        if not isinstance(item, dict):
            continue
        try:
            line = int(item["line"])
        except (KeyError, TypeError, ValueError):
            continue
        severity = item.get("severity")
        issues.append({
            "line": line,
            "severity": severity if severity in SEVERITIES else "mineur",
            "category": item.get("category", "bug"),
            "message": str(item.get("message", "")),
            "suggestion": str(item.get("suggestion", "")),
        })
    return issues


def number_diff(file_diff: str) -> str:
    """Réécrit un diff Git avec le numéro de ligne (nouveau fichier) devant chaque ligne.

    Les petits modèles se trompent facilement en comptant les lignes : on leur donne
    directement le bon numéro."""
    out, current, in_hunk = [], 0, False
    for line in file_diff.splitlines():
        hunk = HUNK_RE.match(line)
        if hunk:
            current, in_hunk = int(hunk.group(1)), True
            continue
        if not in_hunk:
            continue  # en-têtes du diff (diff --git, index, ---, +++)
        if line.startswith("+"):
            out.append(f"{current:>4} | + {line[1:]}")
            current += 1
        elif line.startswith("-"):
            out.append(f"     | - {line[1:]}")
        else:
            out.append(f"{current:>4} |   {line[1:]}")
            current += 1
    return "\n".join(out)


def review_with_llm(file_path: str, file_diff: str) -> list[dict]:
    user_text = f"Fichier : {file_path}\n\n{number_diff(file_diff)}"
    raw = _call_anthropic(user_text) if PROVIDER == "anthropic" else _call_ollama(user_text)
    if os.environ.get("LLM_DEBUG"):
        print(f"--- réponse brute du LLM pour {file_path} ---\n{raw}\n")
    source = "llm" if PROVIDER == "anthropic" else f"llm({OLLAMA_MODEL})"
    return [{"file": file_path, "source": source, **i} for i in parse_issues(raw)]