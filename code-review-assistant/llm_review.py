"""Revue de code par un LLM (API Anthropic) avec réponse JSON structurée."""
import json
import os

import anthropic

MODEL = os.environ.get("REVIEW_MODEL", "claude-sonnet-5-5")

SYSTEM_PROMPT = """Tu es un relecteur de code senior. Tu reçois le diff d'un fichier.
Analyse UNIQUEMENT les lignes ajoutées (préfixe +) et signale :
bugs et cas limites oubliés, failles de sécurité, problèmes de performance,
lisibilité et maintenabilité.

Règles :
- Ne signale que des problèmes réels, jamais de remarque vague.
- "line" est le numéro de ligne dans le NOUVEAU fichier.
- Donne une correction concrète dans "suggestion".
- S'il n'y a rien à signaler, renvoie une liste vide.

Réponds UNIQUEMENT avec un tableau JSON, sans texte autour ni balises Markdown :
[{"line": int, "severity": "critique|important|mineur",
  "category": "bug|sécurité|performance|style",
  "message": "explication courte", "suggestion": "correction proposée"}]"""


def review_with_llm(file_path: str, file_diff: str) -> list[dict]:
    client = anthropic.Anthropic()  # lit ANTHROPIC_API_KEY dans l'environnement
    response = client.messages.create(
        model=MODEL,
        max_tokens=2000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user",
                   "content": f"Fichier : {file_path}\n\n{file_diff}"}],
    )
    text = "".join(b.text for b in response.content if b.type == "text")
    text = text.replace("```json", "").replace("```", "").strip()
    try:
        items = json.loads(text)
    except json.JSONDecodeError:
        print(f"[!] Réponse LLM illisible pour {file_path}")
        return []
    return [{"file": file_path, "source": "llm", **item} for item in items]