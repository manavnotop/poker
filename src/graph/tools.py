"""LangGraph tools for AI agents to interact with the poker game."""

from langchain_core.tools import tool
from typing_extensions import TypedDict


class GameStateForAgent(TypedDict):
    """Game state visible to an AI agent."""

    player_id: int
    player_name: str
    player_stack: int
    hole_cards: list[str] | None
    community_cards: list[str]
    pot: int
    current_player: int
    round: str
    legal_actions: list[str]
    min_bet: int | None
    min_raise: int | None
    pot_odds: float | None
    opponents: list[dict]


class PlayerInfoForAgent(TypedDict):
    """Public info about an opponent."""

    player_id: int
    name: str
    stack: int
    status: str
    bet_this_round: int


@tool
def get_game_state(player_id: int, state: dict) -> str:
    """Get the current game state visible to a player.

    This provides all public information plus the player's private hole cards.
    DO NOT share other players' hole cards.
    """
    try:
        # Extract state for player
        player_stack = state.get("player_stacks", {}).get(player_id, 0)
        hole_cards = state.get("player_hole_cards", {}).get(player_id)
        community_cards = state.get("community_cards", [])
        pot = state.get("pot", 0)
        current_player = state.get("current_player")
        round_phase = state.get("round_phase", "preflop")
        legal_actions = state.get("legal_actions", [])

        # Get opponent info (without their hole cards)
        opponents = []
        player_names = state.get("player_names", [])
        player_stacks = state.get("player_stacks", {})
        player_status = state.get("player_status", {})
        player_bets = state.get("player_bets", {})

        for pid, name in enumerate(player_names):
            if pid != player_id:
                opponents.append(
                    {
                        "player_id": pid,
                        "name": name,
                        "stack": player_stacks.get(pid, 0),
                        "status": player_status.get(pid, "unknown"),
                        "bet_this_round": player_bets.get(pid, 0),
                    }
                )

        game_state = {
            "player_id": player_id,
            "player_name": player_names[player_id]
            if player_id < len(player_names)
            else "Unknown",
            "player_stack": player_stack,
            "hole_cards": hole_cards,
            "community_cards": community_cards,
            "pot": pot,
            "current_player": current_player,
            "round": round_phase,
            "legal_actions": legal_actions,
            "pot_odds": state.get("pot_odds"),
            "opponents": opponents,
        }

        return f"""# Game State

**Your Position**: {game_state["player_name"]} (Player {player_id + 1})
**Your Stack**: ${game_state["player_stack"]}
**Your Hole Cards**: {", ".join(game_state["hole_cards"]) if game_state["hole_cards"] else "Not dealt"}

**Community Cards**: {", ".join(game_state["community_cards"]) if game_state["community_cards"] else "None"}
**Pot**: ${game_state["pot"]}
**Round**: {game_state["round"].upper()}
**Current Player**: Player {game_state["current_player"] + 1 if game_state["current_player"] is not None else "None"}

**Legal Actions**: {", ".join(game_state["legal_actions"]) if game_state["legal_actions"] else "None"}
**Pot Odds**: {f"{game_state['pot_odds']:.1%}" if game_state["pot_odds"] else "N/A"}

**Opponents**:
{chr(10).join([f"- {opp['name']}: ${opp['stack']} ({opp['status']})" for opp in game_state["opponents"]])}"""

    except Exception as e:
        return f"Error getting game state: {e}"


@tool
def get_legal_actions(state: dict) -> str:
    """Get the list of legal actions for the current player."""
    legal_actions = state.get("legal_actions", [])
    if not legal_actions:
        return "No legal actions available."

    action_descriptions = []
    for action in legal_actions:
        if action == "fold":
            action_descriptions.append("- **fold**: Give up your hand")
        elif action == "check":
            action_descriptions.append("- **check**: Pass (only if no bet to call)")
        elif action == "call":
            call_amount = state.get("pot_odds")
            if call_amount:
                action_descriptions.append(
                    f"- **call**: Match the current bet (~${int(call_amount * 4)})"
                )
            else:
                action_descriptions.append("- **call**: Match the current bet")
        elif action == "bet":
            min_bet = state.get("min_bet")
            action_descriptions.append(f"- **bet**: Place a bet (minimum: ${min_bet})")
        elif action == "raise":
            min_raise = state.get("min_raise")
            action_descriptions.append(
                f"- **raise**: Increase the bet (minimum raise: ${min_raise})"
            )

    return f"**Legal Actions:**\n{chr(10).join(action_descriptions)}"


@tool
def apply_action(
    player_id: int,
    action: str,
    amount: int | None = None,
    state: dict | None = None,
) -> str:
    """Apply an action to the game state.

    Args:
        player_id: Your player ID
        action: The action to take (fold, check, call, bet, raise)
        amount: For bet/raise actions, the amount
        state: Current game state

    Returns:
        Confirmation or error message
    """
    if state is None:
        return "Error: No game state provided"

    # Validate it's this player's turn
    current_player = state.get("current_player")
    if current_player != player_id:
        player_num = current_player + 1 if current_player is not None else None
        return f"Error: It's not your turn. Current player is {player_num}"

    # Validate action is legal
    legal_actions = state.get("legal_actions", [])
    if action not in legal_actions:
        return (
            f"Error: '{action}' is not a legal action. Legal actions: {legal_actions}"
        )

    # Validate amount for bet/raise
    if action in ("bet", "raise"):
        if amount is None:
            return f"Error: Amount required for {action}"
        if action == "raise":
            min_raise = state.get("min_raise")
            if min_raise is not None and amount < min_raise:
                return (
                    f"Error: Raise amount ${amount} is below minimum raise ${min_raise}"
                )
        max_raise = state.get("max_raise")
        if max_raise is not None and amount > max_raise:
            return f"Error: Raise amount ${amount} exceeds your stack ${max_raise}"
        stack = state.get("player_stacks", {}).get(player_id, 0)
        if amount > stack:
            return f"Error: Insufficient chips. You have ${stack}"

    return f"Action '{action}' {'with amount ' + str(amount) if amount else ''} will be applied."


@tool
def get_hand_odds(state: dict, player_id: int) -> str:
    """Get pot odds and basic hand information."""
    pot_odds = state.get("pot_odds")
    hole_cards = state.get("player_hole_cards", {}).get(player_id, [])
    community_cards = state.get("community_cards", [])

    # Simple pot odds explanation
    if pot_odds is None:
        odds_info = "Pot odds not available."
    else:
        ratio = (1 - pot_odds) / pot_odds if pot_odds > 0 else 0
        odds_info = f"""**Pot Odds**: {pot_odds:.1%}
**Implied Odds**: Approximately {ratio:.1f}:1

This means for every $1 you call, you need to win about ${ratio:.1f} more to break even.
"""

    # Hand strength indicator
    hand_info = ""
    if hole_cards and len(hole_cards) == 2:
        suited = hole_cards[0][1] == hole_cards[1][1] if len(hole_cards) == 2 else False
        connected = (
            abs(ord(hole_cards[0][0]) - ord(hole_cards[1][0])) in (1, 12)
            if len(hole_cards) == 2
            else False
        )
        high_card = (
            max(hole_cards[0][0], hole_cards[1][0]) if len(hole_cards) == 2 else ""
        )

        hand_type = []
        if high_card in ["A", "K", "Q", "J"]:
            hand_type.append(f"High card {high_card}")
        if suited:
            hand_type.append("suited")
        if connected:
            hand_type.append("connected")

        hand_info = f"**Your Hand**: {', '.join(hole_cards)} ({', '.join(hand_type) if hand_type else 'offsuit'})"

    if community_cards:
        hand_info += f"\n**Board**: {', '.join(community_cards)}"

    return f"{odds_info}\n{hand_info}"
