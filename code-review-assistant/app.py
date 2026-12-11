"""Interface web (Streamlit) de l'assistant de revue de code.

Lancer :  streamlit run app.py
"""
import os
import tempfile

import streamlit as st

from evaluate import fake_diff
from llm_review import PROVIDER, llm_available, review_with_llm
from report import ICONS, merge
from static_analysis import run_static

st.set_page_config(page_title="Assistant de revue de code", page_icon="🤖", layout="wide")
st.title("🤖 Assistant intelligent de revue de code")
st.caption("Analyse statique (flake8 + bandit) combinée à un LLM")

has_key = llm_available()

# ---------- Barre latérale ----------
with st.sidebar:
    st.header("Options")
    st.caption(f"Fournisseur LLM : {PROVIDER}")
    use_llm = st.checkbox("Activer l'analyse par LLM", value=has_key, disabled=not has_key)
    if not has_key:
        st.info("Aucun LLM disponible : analyse statique seule.")
    severities = st.multiselect("Gravités à afficher",
                                ["critique", "important", "mineur"],
                                default=["critique", "important", "mineur"])

# ---------- Entrée ----------
uploaded = st.file_uploader("Charger un fichier Python", type=["py"])
default_code = uploaded.getvalue().decode("utf-8") if uploaded else (
    'password = "admin123"\n'
    'resultat = eval(input("Calcul : "))\n')
code = st.text_area("Ou colle ton code ici", value=default_code, height=300)

# ---------- Analyse ----------
if st.button("Analyser", type="primary"):
    if not code.strip():
        st.warning("Colle du code Python à analyser.")
        st.stop()

    n_lines = len(code.splitlines())
    issues = []

    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False,
                                     encoding="utf-8") as tmp:
        tmp.write(code)
        tmp_path = tmp.name
    try:
        with st.spinner("Analyse statique..."):
            issues += run_static(tmp_path, set(range(1, n_lines + 1)))
        if use_llm:
            with st.spinner("Analyse par le LLM..."):
                try:
                    issues += review_with_llm(tmp_path, fake_diff(tmp_path, code))
                except Exception as error:
                    st.error(f"LLM indisponible : {error}")
    finally:
        os.unlink(tmp_path)

    results = [i for i in merge(issues) if i["severity"] in severities]

    # ---------- Résultats ----------
    st.subheader("Résultats")
    cols = st.columns(3)
    for col, level in zip(cols, ["critique", "important", "mineur"]):
        col.metric(f"{ICONS[level]} {level}",
                   sum(i["severity"] == level for i in results))

    if not results:
        st.success("✅ Aucun problème détecté.")
    for i in results:
        with st.expander(f"{ICONS.get(i['severity'], '•')} ligne {i['line']} — "
                         f"{i['message'][:80]}", expanded=True):
            st.markdown(f"**Gravité :** {i['severity']}  \n"
                        f"**Catégorie :** {i.get('category', '?')}  \n"
                        f"**Source :** {i['source']}")
            st.write(i["message"])
            if i.get("suggestion"):
                st.info(f"💡 {i['suggestion']}")