# Assistant intelligent de revue de code

Outil qui relit automatiquement un changement de code Python (diff Git ou Pull Request) et produit des remarques classées par gravité. Il combine :

- une **analyse statique** (flake8 et bandit), fiable sur les motifs connus ;
- un **modèle de langage local et gratuit** (Ollama, `qwen2.5-coder`), qui repère des erreurs de logique.

Les remarques sont affichées dans le terminal, dans une interface web (Streamlit) ou postées en commentaire d'une Pull Request GitHub.

**Auteurs :** ferdaous el moussati Hajar ben lemlih  · **Encadrant :salma aitoussous · Filière :5AISDR7

## Fonctionnement

```
Diff Git ──► Analyse statique (flake8 + bandit) ──┐
         └─► Analyse LLM (Ollama, numéros de ligne) ──┴─► Fusion (doublons, gravité) ──► Terminal / PR / Interface
```

Chaque remarque contient : fichier, ligne, gravité (`critique`, `important`, `mineur`), catégorie, message, suggestion et source (`flake8`, `bandit` ou `llm`).

## Installation

Prérequis : Python 3.9 ou plus, Git, et [Ollama](https://ollama.com) pour la partie LLM.

```bash
cd code-review-assistant
python -m venv venv
venv\Scripts\Activate.ps1          # Windows PowerShell
# source venv/bin/activate         # Linux / Mac
pip install -r requirements.txt
ollama pull qwen2.5-coder:3b       # ~2 Go de RAM libre ; le modèle 7b en demande ~6 Go
```

## Utilisation

**Ligne de commande**, dans un dépôt Git contenant du code Python :

```bash
python main.py --base HEAD~1                        # compare au commit précédent
python main.py --base main                          # compare à la branche main
python main.py --base HEAD~1 --no-llm               # analyse statique seule
python main.py --base origin/main --markdown review.md   # écrit aussi un rapport Markdown
```

**Interface web :**

```bash
streamlit run app.py
```

Ouvre `http://localhost:8501`, colle du code ou charge un fichier `.py`, puis clique sur **Analyser**.

**Choix du modèle :**

```bash
$env:OLLAMA_MODEL="qwen2.5-coder:7b"   # PowerShell ; export OLLAMA_MODEL=... sous Linux / Mac
```

| Variable | Rôle | Défaut |
|---|---|---|
| `LLM_PROVIDER` | `ollama` (gratuit, local) ou `anthropic` (API payante) | `ollama` |
| `OLLAMA_MODEL` | Modèle Ollama utilisé | `qwen2.5-coder:3b` |
| `OLLAMA_URL` | Adresse du serveur Ollama | `http://localhost:11434` |
| `ANTHROPIC_API_KEY` | Clé API (si `LLM_PROVIDER=anthropic`) | aucune |
| `LLM_DEBUG` | Affiche la réponse brute du LLM (`1`) | désactivé |

Ne mets jamais une clé API dans le code ou dans le dépôt.

## Intégration GitHub

Le workflow `.github/workflows/review.yml` se lance à chaque Pull Request, analyse le diff et poste le rapport en commentaire. Il exécute l'**analyse statique seule** : Ollama n'est pas disponible sur les serveurs GitHub. Pour qu'il puisse commenter : **Settings → Actions → General → Workflow permissions → Read and write permissions**.

## Évaluation

Le jeu de test (`code-review-assistant/tests/`) comporte trois niveaux de difficulté, chacun avec un `expected.json` listant les bugs attendus et un fichier sans défaut pour détecter les fausses alertes.

| Niveau | Fichiers | Bugs | Contenu |
|---|---|---|---|
| 1 · facile | 10 | 12 | Motifs classiques (SQL, `eval`, secrets, imports inutilisés) |
| 2 · moyen | 10 | 9 | Erreurs de logique et de sécurité (récursion, MD5, `pickle`) |
| 3 · difficile | 6 | 13 | Code de 20 à 30 lignes (cache, session, compte bancaire) |

```bash
python evaluate.py --no-llm          # analyse statique seule
python evaluate.py --detail          # statique + LLM + hybride, bug par bug
python evaluate.py --level niveau2   # un seul niveau
```

Une remarque est correcte si elle tombe à ±1 ligne du bug attendu. Résultats sur les 34 bugs :

| Configuration | Bugs trouvés | Précision | Rappel | F1 |
|---|---|---|---|---|
| Statique seule | 14/34 | 0,82 | 0,41 | 0,55 |
| Hybride, modèle 3b | 16/34 | 0,86 | 0,47 | 0,61 |
| **Hybride, modèle 7b** | **21/34** | 0,89 | **0,62** | **0,73** |

Le modèle 7b fait passer le rappel du niveau 2 de 0,44 à 0,89. Au niveau 3, aucun LLM local testé ne détecte les bugs de logique métier.

## Structure du dépôt

```
.github/workflows/review.yml     workflow GitHub Actions
code-review-assistant/
├── main.py                      point d'entrée en ligne de commande
├── static_analysis.py           lecture du diff, flake8, bandit
├── llm_review.py                appel au LLM (Ollama ou Anthropic)
├── report.py                    fusion, tri, affichage, export Markdown
├── evaluate.py                  précision, rappel et F1 par niveau
├── app.py                       interface Streamlit
├── requirements.txt
└── tests/niveau1_facile, niveau2_moyen, niveau3_difficile
```

## Limites

- Jeu de test petit (26 fichiers, 34 bugs) : les chiffres indiquent une tendance.
- Le prompt reprend des familles de bugs du niveau 1, ce qui favorise les résultats sur ce niveau.
- Le LLM ne voit que le diff d'un fichier, pas le reste du projet.
- Seul Python est géré. Les petits modèles locaux se trompent parfois de catégorie ou de gravité.
