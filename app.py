"""Small Streamlit front end for the completed levels."""

import streamlit as st

from runpilot.costs import estimate_usd
from runpilot.level0 import generate_response
from runpilot.level1 import answer


st.set_page_config(page_title="RunPilot AI", page_icon="🏃", layout="centered")
st.title("RunPilot AI")
st.caption("Coach de course à pied · version de la semaine 2")

level = st.selectbox("Niveau", ["0 — Réponse simple", "1 — Réponse avec sources"])
question = st.text_area("Votre question", placeholder="Comment commencer à courir ?", height=110)
if st.button("Envoyer", type="primary") and question.strip():
    try:
        with st.spinner("Préparation de la réponse…"):
            result = generate_response(question) if level.startswith("0") else answer(question)
        st.subheader("Réponse")
        st.write(result.text)
        sources = getattr(result, "sources", [])
        if sources:
            st.subheader("Sources")
            for source in sources:
                st.markdown(f"- [{source['marker']}] [{source['title']}]({source['url']}) — {source['publisher']}")
        elif level.startswith("1"):
            st.caption("Aucune source disponible pour cette réponse.")
        cost = estimate_usd(result.input_tokens, result.output_tokens)
        with st.expander("Détails de l'exécution"):
            st.write(f"Niveau : {level}")
            st.write(f"Modèle : {result.model}")
            st.write(f"Durée : {result.latency_ms:.0f} ms")
            st.write(f"Tokens LLM : entrée {result.input_tokens}, sortie {result.output_tokens}")
            st.write(f"Coût LLM estimé : ${cost:.6f}" if cost is not None else "Coût LLM : tarif non configuré")
            if level.startswith("1"):
                st.caption("La recherche par embeddings est hors de cette estimation de coût.")
            if hasattr(result, "hits"):
                st.write("Recherche top‑5 :")
                st.dataframe([{"Extrait": hit.chunk.id, "Similarité": round(hit.similarity, 3)}
                              for hit in result.hits], hide_index=True)
            st.caption("Traces JSONL : results/runs.jsonl")
    except Exception as exc:
        st.error(f"La réponse n'a pas pu être générée : {exc}")
