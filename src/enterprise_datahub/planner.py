"""Offline, deterministic LangGraph orchestration for reviewed reports."""
import argparse
import json
from dataclasses import asdict, dataclass
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from enterprise_datahub.catalogue import CATALOGUE, resolve
from enterprise_datahub.sql_policy import MAX_ROWS, QueryRejected, Report


@dataclass(frozen=True, slots=True)
class Plan:
    status: Literal["approved", "unsupported", "invalid_input", "policy_rejected"]
    report: Report | None = None
    grain: str = ""
    rule: str = ""


class _State(TypedDict, total=False):
    question: str
    limit: int
    selected: str
    plan: Plan


def _normalise(value: str) -> str:
    return " ".join(value.casefold().split()).removesuffix("?")


def _select(state: _State) -> _State:
    question = state["question"]
    limit = state["limit"]
    if (not isinstance(question, str) or not 1 <= len(question) <= 512
            or not question.strip() or type(limit) is not int or not 1 <= limit <= MAX_ROWS):
        return {"plan": Plan("invalid_input")}
    key = _normalise(question)
    matches = [spec.name for spec in CATALOGUE if key in (spec.name, _normalise(spec.question))]
    if len(matches) != 1:
        return {"plan": Plan("unsupported")}
    return {"selected": matches[0]}


def _route(state: _State) -> Literal["validate", "stop"]:
    return "validate" if "selected" in state else "stop"


def _validate(state: _State) -> _State:
    try:
        report = resolve(state["selected"], state["limit"])
    except QueryRejected:
        return {"plan": Plan("policy_rejected")}
    spec = next(item for item in CATALOGUE if item.name == report.name)
    return {"plan": Plan("approved", report, spec.grain, spec.rule)}


def _build() -> CompiledStateGraph:
    graph = StateGraph(_State)
    graph.add_node("select_report", _select)
    graph.add_node("validate", _validate)
    graph.add_edge(START, "select_report")
    graph.add_conditional_edges("select_report", _route, {"validate": "validate", "stop": END})
    graph.add_edge("validate", END)
    return graph.compile()


_GRAPH = _build()


def plan_report(question: str, limit: int = MAX_ROWS) -> Plan:
    """Start with fresh input only. Never accept caller-supplied graph state."""
    result = _GRAPH.invoke({"question": question, "limit": limit})
    return result["plan"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Preview an approved report without running SQL")
    parser.add_argument("question")
    parser.add_argument("--limit", type=int, default=MAX_ROWS)
    args = parser.parse_args()
    plan = plan_report(args.question, args.limit)
    print(json.dumps(asdict(plan), indent=2))
    if plan.report is None:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
