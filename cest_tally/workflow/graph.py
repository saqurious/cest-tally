"""Intake -> Read -> Extract -> Normalise -> Validate -> (Repair -> Normalise)* -> Finalise.

Node bodies are stubs: they pass state through so the graph compiles and runs.
"""
from langgraph.graph import END, StateGraph

from cest_tally.models.schema import Document
from cest_tally.models.settings import get_settings
from cest_tally.repair.agent import repair
from cest_tally.rules.validation import run_checks
from cest_tally.workflow.state import State


def intake(state: State) -> dict:
    return {}


def read(state: State) -> dict:
    return {}


def extract(state: State) -> dict:
    return {"document": state.get("document") or Document()}


def normalise(state: State) -> dict:
    return {}


def validate(state: State) -> dict:
    doc = state["document"]
    doc.checks = run_checks(doc)
    return {"document": doc, "failed_checks": [c.check_id for c in doc.checks if not c.passed]}


def repair_node(state: State) -> dict:
    return repair(state)


def finalise(state: State) -> dict:
    return {}


def route_after_validate(state: State) -> str:
    """Repair only while checks fail and attempts remain; otherwise finish."""
    s = get_settings()
    if state.get("failed_checks") and state.get("repair_attempts", 0) < s.repair_max_attempts:
        return "repair"
    return "finalise"


def build_graph():
    g = StateGraph(State)
    for name, fn in [
        ("intake", intake), ("read", read), ("extract", extract), ("normalise", normalise),
        ("validate", validate), ("repair", repair_node), ("finalise", finalise),
    ]:
        g.add_node(name, fn)
    g.set_entry_point("intake")
    g.add_edge("intake", "read")
    g.add_edge("read", "extract")
    g.add_edge("extract", "normalise")
    g.add_edge("normalise", "validate")
    g.add_conditional_edges("validate", route_after_validate, {"repair": "repair", "finalise": "finalise"})
    g.add_edge("repair", "normalise")
    g.add_edge("finalise", END)
    return g.compile()
