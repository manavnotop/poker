"""Single-node LangGraph for poker hand execution.

PokerKit is the single source of truth for all game logic.
This node orchestrates LLM decisions using PokerKit state.
"""

import logging
from typing import TYPE_CHECKING

from src.graph.engine_adapter import get_adapter
from src.graph.state import PokerState

if TYPE_CHECKING:
    from src.agents.openrouter_client import PokerActionOutput

logger = logging.getLogger(__name__)


def format_game_state(state: dict, player_id: int) -> str:
    """Format game state as string for LLM."""
    hole_cards = state.get("player_hole_cards", {}).get(player_id, [])
    community = state.get("community_cards", [])
    pot = state.get("pot", 0)
    stacks = state.get("player_stacks", {})
    phase = state.get("round_phase", "preflop")
    to_call = state.get("to_call")
    min_raise = state.get("min_raise")

    # Position info
    position_label = state.get("position_label")
    button_idx = state.get("button_index", -1)
    sb_idx = state.get("sb_index", -1)
    bb_idx = state.get("bb_index", -1)

    opponents = []
    for pid, pname in enumerate(state.get("player_names", [])):
        if pid != player_id:
            status = state.get("player_status", {}).get(pid, "unknown")
            stack = stacks.get(pid, 0)
            opponents.append(f"{pname}: {status}, {stack} chips")

    opponent_str = "\n".join(opponents) if opponents else "No other players"

    pot_odds = state.get("pot_odds")
    pot_odds_str = f"{pot_odds:.1%}" if pot_odds else "N/A"

    # Build position string
    position_str = ""
    if position_label:
        position_str = f"\nPosition: {position_label}"
        if player_id == sb_idx:
            position_str += " (Small Blind)"
        elif player_id == bb_idx:
            position_str += " (Big Blind)"
        elif player_id == button_idx:
            position_str += " (Button)"

    return f"""
=== POKER GAME STATE ===
Hand: {state.get("hand_number", 1)} / {state.get("total_hands_to_play", 3)}
Phase: {phase}
Pot: {pot} | To Call: {to_call if to_call else 0} | Min Raise: {min_raise if min_raise else "N/A"}

Your Stack: {stacks.get(player_id, 0)}
Your Hole Cards: {", ".join(hole_cards) if hole_cards else "None"}
Community Cards: {", ".join(community) if community else "None"}{position_str}

Opponents:
{opponent_str}

Legal Actions: {", ".join(state.get("legal_actions", []))}
Pot Odds: {pot_odds_str}
"""


async def _get_action_from_llm(state: dict, player_id: int) -> "PokerActionOutput":
    """Get single player action from LLM."""
    from src.agents.openrouter_client import OpenRouterPokerClient

    adapter = get_adapter()
    if adapter is None:
        raise ValueError("No adapter available")

    game_state = adapter._get_state_for_graph()
    legal_actions = game_state.get("legal_actions", [])

    if not legal_actions:
        raise ValueError(f"No legal actions for player {player_id}")

    player_name = game_state["player_names"][player_id]
    client = OpenRouterPokerClient(
        model=game_state["player_models"].get(player_id),
        personality=game_state["player_personalities"].get(player_id),
    )

    return await client.decide(
        format_game_state(game_state, player_id), legal_actions, player_name
    )


async def play_hand_node(state: PokerState) -> None:
    """Execute one complete hand using PokerKit as source of truth.

    This node:
    1. Starts a new PokerKit hand
    2. While PokerKit reports legal actions, query LLM and apply
    3. When hand ends, record summary and return

    Graph structure: START → play_hand → END
    """
    adapter = get_adapter()
    if adapter is None:
        raise ValueError("No adapter available")

    logger.info(f"Starting hand {adapter._current_hand}")

    # Start new hand (handles blinds, hole cards via PokerKit automations)
    if adapter._current_hand == 1 or adapter._engine.status is False:
        # Fresh hand - PokerKit automations handle blinds and dealing
        pass
    else:
        # Continue existing hand
        pass

    # Process actions until hand is complete
    action_count = 0
    max_actions = 500  # Safety limit

    while adapter.has_legal_actions() and action_count < max_actions:
        action_count += 1

        # Get current player from PokerKit
        current_player = adapter.get_current_player()
        if current_player is None:
            logger.warning("No current player, breaking")
            break

        # Get state from PokerKit only
        game_state = adapter._get_state_for_graph()
        legal_actions = game_state.get("legal_actions", [])

        if not legal_actions:
            logger.warning(f"No legal actions for player {current_player}, breaking")
            break

        # Query LLM
        try:
            result = await _get_action_from_llm(game_state, current_player)
        except Exception as e:
            logger.error(f"Error getting LLM action: {e}")
            # Default to fold on error
            result = type(
                "PokerActionOutput",
                (),
                {"action": "fold", "amount": None, "reasoning": f"Error: {e}"},
            )()

        amount = result.amount if result.action in ("bet", "raise") else None

        # Record LLM response
        adapter.record_llm_response(
            player_id=current_player,
            model=game_state["player_models"].get(current_player),
            prompt=format_game_state(game_state, current_player),
            response={
                "action": result.action,
                "amount": result.amount,
                "reasoning": result.reasoning,
            },
        )

        # Apply action via PokerKit
        phase_before = adapter.extractor._get_betting_round()
        action_result = adapter.apply_action(current_player, result.action, amount)

        if "error" in action_result:
            logger.warning(f"Action rejected: {action_result['error']}")
            continue

        # Record action
        player_name = adapter.player_names[current_player]
        adapter.record_action(current_player, result.action, amount, phase=phase_before)

        logger.info(f"{player_name} {result.action}" + (f" {amount}" if amount else ""))

    if action_count >= max_actions:
        logger.warning(
            f"Hit action limit ({max_actions}) in hand {adapter._current_hand}"
        )

    # Resolve the hand by pushing chips to winners
    # This must happen BEFORE recording the summary so payoffs are correct
    if hasattr(adapter._engine, "can_push_chips") and adapter._engine.can_push_chips():
        logger.info("Pushing chips to resolve hand")
        adapter._engine.push_chips()

    # Hand complete - record summary with resolved state
    logger.info(f"Hand {adapter._current_hand} complete, recording summary")
    adapter.record_hand_summary()
