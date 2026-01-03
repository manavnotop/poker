"""Minimal LangGraph definition for poker game orchestration.

PokerKit is the single source of truth for all game logic.
LangGraph is used only for orchestrating LLM decisions.
"""

from langgraph.graph import START, StateGraph

from src.graph.nodes import play_hand_node
from src.graph.state import PokerState


def create_poker_graph() -> StateGraph:
    """Create minimal poker game graph - one node per hand.

    Structure: START → play_hand → END

    The play_hand_node handles one complete hand:
    1. Starts a new PokerKit hand
    2. While PokerKit reports legal actions, query LLM and apply
    3. When hand ends, record summary and return
    """
    builder = StateGraph(PokerState)
    builder.add_node("play_hand", play_hand_node)
    builder.add_edge(START, "play_hand")
    return builder


def compile_graph():
    """Create and compile the graph."""
    return create_poker_graph().compile()
