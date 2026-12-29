"""Raya's brain: a LangGraph flow around an LLM.

START -> prepare (add instructions, keep recent history) -> reply (call the LLM) -> END

Ride booking can be added later as new steps in build_graph().
"""
import os, re
from pathlib import Path
from typing import TypedDict

PROMPT = Path(__file__).parent / "config" / "prompt.txt"


class State(TypedDict, total=False):
    history: list      # saved chat: [{"role": "user" | "assistant", "content": "..."}]
    messages: list     # what is sent to the LLM
    text: str          # Raya's reply
    language: str      # for example "hi-IN"


def prepare(state):
    recent = state["history"][-int(os.environ.get("HISTORY_MESSAGES", 20)):]
    while recent and recent[0]["role"] != "user":
        recent = recent[1:]
    return {"messages": [{"role": "system", "content": PROMPT.read_text(encoding="utf-8")}, *recent]}


def split_language(raw):
    m = re.match(r"\s*\[([A-Za-z]{2,3}(?:-[A-Za-z]{2,4})?)\]\s*", raw)
    return (raw[m.end():].strip(), m.group(1)) if m else (raw.strip(), "")


def plain_text(content):
    if isinstance(content, str):
        return content
    return "".join(b if isinstance(b, str) else b.get("text", "") for b in content if isinstance(b, str) or b.get("type") == "text")


def build_graph(llm):
    from langgraph.graph import END, START, StateGraph

    def reply(state):
        text, language = split_language(plain_text(llm.invoke(state["messages"]).content))
        if not text:
            raise RuntimeError("The model returned an empty reply")
        return {"text": text, "language": language}

    graph = StateGraph(State)
    graph.add_node("prepare", prepare)
    graph.add_node("reply", reply)
    graph.add_edge(START, "prepare")
    graph.add_edge("prepare", "reply")
    graph.add_edge("reply", END)
    return graph.compile()


def make_agent():
    from langchain.chat_models import init_chat_model
    llm = init_chat_model(os.environ["LLM_MODEL"], max_tokens=int(os.environ.get("LLM_MAX_TOKENS", 1500)), timeout=60)
    return build_graph(llm)
