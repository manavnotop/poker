"""LangGraph state schema for poker game using Pydantic models."""

from typing import Any, TypedDict

from langgraph.graph import MessagesState
from pydantic import BaseModel, Field


class PokerActionResult(BaseModel):
    """Validated action result from AI."""

    action: str = Field(..., description="fold, check, call, bet, raise")
    amount: int | None = Field(None, description="Amount for bet/raise")
    reasoning: str = Field("", description="AI reasoning for action")


class PlayerConfig(BaseModel):
    """Player configuration."""

    name: str
    model: str = "anthropic/claude-3.5-sonnet"
    personality: str = "balanced"


class GameState(TypedDict):
    """Main game state with reducers."""

    hand_number: int
    total_hands_to_play: int
    round_phase: str
    player_names: list[str]
    player_models: dict[int, str]
    player_personalities: dict[int, str]
    player_stacks: dict[int, int]
    player_hole_cards: dict[int, list[str] | None]
    player_status: dict[int, str]
    community_cards: list[str]
    pot: int
    side_pots: list[dict[str, Any]]
    current_player: int | None
    legal_actions: list[str]
    pot_odds: float | None
    action_reasoning: str | None
    action_result: PokerActionResult | None
    showdown_results: dict[str, Any] | None
    game_over: bool
    winner: int | None
    dealer_position: int
    # Position tracking
    button_index: int
    sb_index: int
    bb_index: int
    position_label: str | None


class PokerState(MessagesState):
    """Full state extending MessagesState for conversation history."""

    game: GameState
    adapter: Any | None
