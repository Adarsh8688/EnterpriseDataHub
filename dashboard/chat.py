"""Streamlit UI for the internal report service."""
import json
from html import escape
from urllib.request import Request, urlopen

import streamlit as st

AI_NAME = "✦ Ask **DataHub AI**"


def _ask(question: str, language: str) -> dict:
    payload = json.dumps({"question": question, "language": language}).encode()
    request = Request("http://analyst:8000/ask", data=payload,
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=9) as response:
        return json.load(response)


def _table(rows: list[dict]) -> str:
    fields = list(rows[0])
    header = "".join(f"<th>{escape(key.replace('_', ' ').title())}</th>" for key in fields)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(str(row[key]))}</td>" for key in fields) + "</tr>"
        for row in rows
    )
    return (f'<div style="overflow:auto;max-height:300px"><table style="width:100%">'
            f"<thead><tr>{header}</tr></thead><tbody>{body}</tbody></table></div>")


def render_chat() -> None:
    st.title(AI_NAME)
    st.caption("Five approved Gold reports · All recorded dates · Each question stands alone")
    language = st.sidebar.selectbox("Answer language", ["auto", "en", "de"],
                                    format_func={"auto": "Automatic", "en": "English", "de": "Deutsch"}.get)
    if st.sidebar.button("Clear conversation"):
        st.session_state.pop("turns", None)
    with st.expander("Example questions · Beispielfragen"):
        for example in ("What is our total revenue?", "Welche Region hat den höchsten Umsatz?",
                        "Monthly sales by region", "Zeige den Bestand pro Lager.",
                        "How did available inventory change?"):
            st.text(example)
    turns = st.session_state.setdefault("turns", [])
    question = st.chat_input("Ask in English or German", max_chars=512)
    if question and question.strip():
        try:
            with st.spinner("Checking the warehouse…"):
                answer = _ask(question, language)
        except (OSError, ValueError):
            st.error("Report unavailable. Check the analyst service and Gold build.")
        else:
            turns.append((question, answer))
            del turns[:-10]
    for prompt, answer in turns:
        with st.chat_message("user"):
            st.text(prompt)
        with st.chat_message("assistant"):
            st.text(answer["message"])
            if answer.get("report"):
                st.caption("Report · " + answer["report"])
            if answer.get("rows"):
                st.html(_table(answer["rows"]))
