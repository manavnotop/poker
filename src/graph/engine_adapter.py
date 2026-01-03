"""Simplified adapter layer connecting LangGraph state to pokerkit engine.

PokerKit is the single source of truth for all game logic.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from pokerkit import Automation, Mode, NoLimitTexasHoldem

from .state_extractor import PokerStateExtractor

logger = logging.getLogger(__name__)

_adapter_instance = None


def get_adapter() -> "PokerGameAdapter | None":
    """Get the current adapter instance."""
    return _adapter_instance


def set_adapter(adapter: "PokerGameAdapter") -> None:
    """Set the adapter instance."""
    global _adapter_instance
    _adapter_instance = adapter


@dataclass
class PokerGameAdapter:
    """Unified interface to pokerkit engine for LangGraph."""

    player_names: list[str]
    starting_stack: int = 2000
    small_blind: int = 10
    big_blind: int = 20
    total_hands: int = 3
    _ai_agents: dict[int, dict] = field(default_factory=dict)
    _current_hand: int = 1
    _engine: Any = field(init=False)
    _action_history: list[dict] = field(default_factory=list)
    _hand_summaries: list[dict] = field(default_factory=list)
    _llm_responses: list[dict] = field(default_factory=list)
    _starting_stacks_at_hand: dict[int, int] = field(default_factory=dict)

    def __post_init__(self):
        # Record starting stacks BEFORE engine creation (blinds not yet posted)
        self._record_starting_stacks()
        self._create_new_engine()

    def _create_new_engine(self, stacks: list[int] | None = None):
        """Create a new poker engine instance."""
        num_players = len(self.player_names)
        stacks = stacks or [self.starting_stack] * num_players

        automations = (
            Automation.ANTE_POSTING,
            Automation.BET_COLLECTION,
            Automation.BLIND_OR_STRADDLE_POSTING,
            Automation.CARD_BURNING,
            Automation.HOLE_DEALING,
            Automation.BOARD_DEALING,
            Automation.HOLE_CARDS_SHOWING_OR_MUCKING,
            Automation.HAND_KILLING,
            Automation.CHIPS_PUSHING,
            Automation.CHIPS_PULLING,
        )

        self._engine = NoLimitTexasHoldem.create_state(
            automations,
            True,
            {-1: 0},
            (self.small_blind, self.big_blind, 0),
            self.big_blind,
            tuple(stacks),
            num_players,
            mode=Mode.CASH_GAME,
        )

    def set_ai_player(
        self, player_id: int, model: str, personality: str | None = None
    ) -> None:
        """Set AI player configuration."""
        self._ai_agents[player_id] = {"model": model, "personality": personality}

    @property
    def extractor(self) -> PokerStateExtractor:
        """Get state extractor for current engine."""
        return PokerStateExtractor(self._engine, self.player_names)

    def _get_hand_context(self) -> dict[str, Any]:
        """Add hand-specific context to state."""
        return {
            "hand_number": self._current_hand,
            "total_hands_to_play": self.total_hands,
            "player_models": {
                pid: info["model"] for pid, info in self._ai_agents.items()
            },
            "player_personalities": {
                pid: info.get("personality") for pid, info in self._ai_agents.items()
            },
            "starting_stack": self.starting_stack,
            "small_blind": self.small_blind,
            "big_blind": self.big_blind,
        }

    def _get_state_for_graph(self) -> dict[str, Any]:
        """Convert pokerkit state to LangGraph state."""
        state = self.extractor.extract()
        state.update(self._get_hand_context())
        return state

    def apply_action(
        self, player_id: int, action: str, amount: int | None = None
    ) -> dict[str, Any]:
        """Apply action through engine with strict validation.

        Canonical action set:
        - fold: surrender hand (legal when to_call > 0)
        - check: pass without betting (legal when to_call == 0)
        - bet: first aggressive action into pot (legal when to_call == 0)
        - call: match existing bet (legal when to_call > 0)
        - raise: re-raise existing bet (legal when to_call > 0)
        """
        action = action.lower()

        # Validation
        to_call = self.extractor._get_call_amount(player_id) or 0

        if action == "call":
            if to_call == 0:
                return {"error": "Cannot call when no bet to call (use check)"}
        elif action == "check":
            if to_call > 0:
                return {"error": "Cannot check when facing a bet"}
        elif action == "bet":
            if to_call > 0:
                action = "raise"
        elif action == "raise":
            if to_call == 0:
                action = "bet"
        elif action == "fold":
            if to_call == 0:
                return {"error": "Cannot fold when no bet to call"}

        # Amount validation
        if action in ("bet", "raise"):
            if amount is None:
                return {"error": "Amount required for bet/raise"}
            min_raise = self.extractor._get_min_raise()
            if min_raise is not None and amount < min_raise:
                return {"error": f"Raise {amount} below min {min_raise}"}
            stack = self._engine.stacks[player_id]
            if amount > stack:
                return {"error": f"Insufficient chips: {stack} < {amount}"}

        # Apply to PokerKit
        try:
            if action == "fold":
                self._engine.fold()
            elif action in ("check", "call"):
                self._engine.check_or_call()
            elif action in ("bet", "raise"):
                self._engine.complete_bet_or_raise_to(amount)
        except Exception as e:
            logger.error(f"PokerKit rejected action {action}: {e}")
            return {"error": f"PokerKit rejected: {e}"}

        self.deal_board_if_needed()
        return self._get_state_for_graph()

    def has_legal_actions(self) -> bool:
        """Check if any player has legal actions using PokerKit."""
        try:
            if self._engine.status is False:
                return False
            return (
                self._engine.can_check_or_call()
                or self._engine.can_fold()
                or self._engine.can_complete_bet_or_raise_to()
            )
        except AttributeError as e:
            logger.error(f"Error checking legal actions: {e}")
            return False

    def get_current_player(self) -> int | None:
        """Get current player from PokerKit."""
        try:
            if self._engine.status is False:
                return None
            return self._engine.actor_index
        except AttributeError as e:
            logger.error(f"Error getting current player: {e}")
            return None

    def deal_board_if_needed(self) -> None:
        """Deal board cards if dealing is pending for the current street."""
        while self._engine.can_deal_board():
            self._engine.deal_board()

    def start_new_hand(self) -> dict[str, Any]:
        """Start a new hand by incrementing counter and creating new engine."""
        self._current_hand += 1

        # Get current stacks
        current_stacks = [
            int(self._engine.stacks[i]) for i in range(len(self.player_names))
        ]
        current_stacks = [max(s, 0) for s in current_stacks]

        # Rebuy for players with 0 chips
        for i in range(len(current_stacks)):
            if current_stacks[i] <= 0:
                current_stacks[i] = self.starting_stack

        # Record starting stacks BEFORE creating new engine (blinds not yet posted)
        self._record_starting_stacks(stacks=current_stacks)
        self._create_new_engine(stacks=current_stacks)

        return self._get_state_for_graph()

    def record_action(
        self,
        player_id: int,
        action: str,
        amount: int | None = None,
        phase: str | None = None,
    ):
        """Record an action to persistent history."""
        captured_phase = (
            phase if phase is not None else self.extractor._get_betting_round()
        )

        self._action_history.append(
            {
                "hand": self._current_hand,
                "player_id": player_id,
                "player_name": self.player_names[player_id],
                "action": action,
                "amount": amount,
                "phase": captured_phase,
            }
        )

    def record_hand_summary(self):
        """Record hand summary after chips have been pushed.

        After push_chips() is called, payoffs are correct (stack - starting_stack)
        and sum to 0.
        """
        # Calculate payoffs from current stacks vs starting stacks at hand start
        # Per PokerKit docs: payoffs = stack - starting_stack
        # After push_chips(), payoffs sum to 0
        try:
            current_stacks = list(self._engine.stacks)
            payoffs = {}
            for pid in range(len(self.player_names)):
                starting = self._starting_stacks_at_hand.get(pid, self.starting_stack)
                current = int(current_stacks[pid])
                payoffs[pid] = current - starting

            winners = [pid for pid, amt in payoffs.items() if amt > 0]

        except Exception as e:
            logger.error(f"Error calculating payoffs from stacks: {e}")
            payoffs = {}
            winners = []

        # Use engine's total_pot_amount for accurate pot
        pot = self.extractor._get_pot()

        self._hand_summaries.append(
            {
                "hand_number": self._current_hand,
                "winners": winners,
                "payoffs": payoffs,
                "pot": pot,
                "community_cards": self.extractor._get_community_cards(),
                "hole_cards": self.extractor._get_all_hole_cards(),
            }
        )

        logger.info(f"Recorded hand {self._current_hand}: winners={winners}, pot={pot}")

    def _record_starting_stacks(self, stacks: list[int] | None = None):
        """Record starting stacks before a new hand begins.

        Must be called BEFORE create_state() to capture true starting stacks.
        The engine will automatically post blinds via Automation.BLIND_OR_STRADDLE_POSTING.
        """
        if stacks is None:
            # For first hand: use starting_stack for all players
            stacks = [self.starting_stack] * len(self.player_names)

        # Store the raw stacks passed in (before blinds)
        self._raw_starting_stacks = list(stacks)

        # Adjust stacks for blinds that will be posted by the engine
        # Small blind posts small_blind, big blind posts big_blind
        adjusted_stacks = list(stacks)
        if len(adjusted_stacks) >= 2:
            adjusted_stacks[1] = adjusted_stacks[1] - self.small_blind  # SB
            adjusted_stacks[2] = adjusted_stacks[2] - self.big_blind  # BB

        self._starting_stacks_at_hand = {
            pid: adjusted_stacks[pid] for pid in range(len(self.player_names))
        }

        logger.debug(f"Recorded starting stacks (pre-blind): {stacks}")
        logger.debug(f"Adjusted for blinds: {adjusted_stacks}")

    def record_llm_response(
        self, player_id: int, model: str, prompt: str, response: dict
    ):
        """Record LLM response for debugging/analysis."""
        self._llm_responses.append(
            {
                "hand": self._current_hand,
                "player_id": player_id,
                "player_name": self.player_names[player_id],
                "model": model,
                "prompt": prompt,
                "response": response,
                "timestamp": datetime.now().isoformat(),
            }
        )

    def get_llm_responses(self) -> list[dict]:
        """Get all LLM responses."""
        return self._llm_responses

    def get_game_history(self) -> dict:
        """Get complete game history."""
        return {
            "actions": self._action_history,
            "hands": self._hand_summaries,
        }


def create_adapter_from_config(config) -> PokerGameAdapter:
    """Create adapter from configuration object."""
    player_names = [a.name for a in config.agents]

    adapter = PokerGameAdapter(
        player_names=player_names,
        starting_stack=config.game.starting_stack,
        small_blind=config.game.small_blind,
        big_blind=config.game.big_blind,
        total_hands=config.game.hands_to_play,
    )

    for i, agent_cfg in enumerate(config.agents):
        adapter.set_ai_player(
            i, agent_cfg.model or "anthropic/claude-3.5-sonnet", agent_cfg.personality
        )

    return adapter
