"""Streamlit interface for RunPilot N0, N1, N2 and N3."""

import streamlit as st

from runpilot.agent import confirm_calendar, run_agent
from runpilot.costs import estimate_usd
from runpilot.level0 import generate_response
from runpilot.level1 import answer
from runpilot.planner import confirm_plan_calendar, run_planner


st.set_page_config(page_title="RunPilot AI", page_icon="🏃", layout="centered")
st.title("RunPilot AI")
st.caption("Coach de course à pied · niveaux 0 à 3")

level = st.selectbox("Niveau", [
    "0 — LLM seul",
    "1 — RAG avec sources",
    "2 — Agent avec outils",
    "3 — Plan-and-Execute",
])
question = st.text_area("Votre question", placeholder="Comment commencer à courir ?", height=110)
if st.button("Envoyer", type="primary") and question.strip():
    try:
        with st.spinner("Préparation de la réponse…"):
            result = (generate_response(question) if level.startswith("0") else
                      answer(question) if level.startswith("1") else
                      run_agent(question) if level.startswith("2") else
                      run_planner(question))
        st.session_state["runpilot_result"] = result
        st.session_state["runpilot_level"] = level
    except Exception as exc:
        st.error(f"La réponse n'a pas pu être générée : {exc}")

result = st.session_state.get("runpilot_result")
shown_level = st.session_state.get("runpilot_level", level)
if result is not None:
    st.subheader("Réponse")
    st.write(result.text)
    for source in getattr(result, "sources", []):
        st.markdown(f"[{source['marker']}] [{source['title']}]({source['url']}) — {source['publisher']}")
    searched = {excerpt["document_id"]: excerpt for tool in getattr(result, "tools", [])
                if tool["name"] == "search_corpus" and tool["status"] == "succeeded"
                for excerpt in tool["result"]["excerpts"]}
    if searched:
        st.markdown("**Sources consultées**")
        for doc_id, excerpt in searched.items():
            st.markdown(f"[{doc_id}] [{excerpt['title']}]({excerpt['url']})")
    if getattr(result, "plan", None):
        st.markdown("**Plan (niveau 3)**")
        st.dataframe([{"Étape": step["id"], "Outil": step["tool"],
                       "Dépend de": ", ".join(step["depends_on"]) or "—"} for step in result.plan],
                     hide_index=True)

    if getattr(result, "state", None) == "pending_confirmation":
        st.subheader("Aperçu des séances")
        st.dataframe(result.sessions, hide_index=True)
        st.warning("Vérifiez les dates, heures et séances avant de confirmer l'export.")
        if st.button("Confirmer et préparer le fichier .ics"):
            try:
                st.session_state["runpilot_result"] = (
                    confirm_plan_calendar(result) if shown_level.startswith("3")
                    else confirm_calendar(result)
                )
                st.rerun()
            except Exception as exc:
                st.error(f"Export impossible : {exc}")
    if getattr(result, "ics", None):
        st.download_button("Télécharger le calendrier .ics", result.ics,
                           file_name="runpilot-training.ics", mime="text/calendar")

    cost = estimate_usd(result.input_tokens, result.output_tokens)
    with st.expander("Détails de l'exécution"):
        st.write(f"Niveau : {shown_level}")
        st.write(f"État : {getattr(result, 'state', 'completed')}")
        st.write(f"Modèle : {result.model}")
        st.write(f"Durée : {result.latency_ms:.0f} ms")
        st.write(f"Tokens LLM : entrée {result.input_tokens}, sortie {result.output_tokens}")
        st.write(f"Coût LLM estimé : ${cost:.6f}" if cost is not None else "Coût LLM : tarif non configuré")
        if hasattr(result, "hits"):
            st.dataframe([{"Extrait": hit.chunk.id, "Similarité": round(hit.similarity, 3)}
                          for hit in result.hits], hide_index=True)
        for step in getattr(result, "steps", []):
            st.json(step)
        llm_calls = sum(step.get("name") in {"llm", "planner", "solver"}
                        for step in getattr(result, "steps", []))
        if llm_calls:
            st.write(f"Appels LLM : {llm_calls}")
        for tool in getattr(result, "tools", []):
            st.json(tool)
        st.caption("Traces JSONL : results/runs.jsonl")
