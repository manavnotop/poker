"""Simplified runner for poker game with AI agents.

PokerKit handles all game state. LangGraph orchestrates LLM calls.
"""

import asyncio
import json
from datetime import datetime

from src.config import load_config
from src.graph.engine_adapter import create_adapter_from_config, set_adapter
from src.graph.graph import compile_graph
from src.ui import clear_screen
from src.ui.render import console, render_game_summary


def save_game_log(adapter, filename: str | None = None) -> str:
    """Save complete game log to JSON file."""

    if filename is None:
        filename = f"game_log{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

    hands = []
    for hand_data in adapter._hand_summaries:
        hand_entry = {
            "hand_number": hand_data.get("hand_number"),
            "timestamp": datetime.now().isoformat(),
            "showdown": {
                "winners": hand_data.get("winners", []),
                "payoffs": hand_data.get("payoffs", {}),
            },
            "pot": hand_data.get("pot"),
            "community_cards": hand_data.get("community_cards", []),
        }

        hand_actions = [
            a
            for a in adapter._action_history
            if a.get("hand") == hand_data.get("hand_number")
        ]
        hand_entry["actions"] = [
            {
                "player_id": a["player_id"],
                "player_name": a["player_name"],
                "street": a["phase"],
                "action": a["action"],
                "amount": a["amount"],
            }
            for a in hand_actions
        ]

        hand_entry["hand_summary"] = {
            "actions": ", ".join(
                f"{a['player_name']} {a['action']}"
                + (f" {a['amount']}" if a.get("amount") else "")
                for a in hand_actions
            ),
            "winner": hand_data.get("winners", [None])[0]
            if hand_data.get("winners")
            else None,
            "net_changes": hand_data.get("payoffs", {}),
        }

        hands.append(hand_entry)

    llm_responses = adapter.get_llm_responses()

    log_data = {
        "hands": hands,
        "llm_responses": llm_responses,
    }

    with open(filename, "w") as f:
        json.dump(log_data, f, indent=2, default=str)

    return filename


async def run_game():
    """Run the poker game with AI agents - plays N hands in a loop.

    Flow:
    1. Create adapter (wraps PokerKit)
    2. Loop N times (from config):
       a. Start new hand in PokerKit
       b. Invoke LangGraph once (handles entire hand)
       c. PokerKit state updated automatically
    3. Save logs and render results
    """
    config = load_config()

    # Create adapter - PokerKit handles all game state
    adapter = create_adapter_from_config(config)
    set_adapter(adapter)

    total_hands = config.game.hands_to_play

    # Compile minimal graph
    graph = compile_graph()

    console.print(
        f"\n[bold yellow]Starting poker game with {total_hands} hands...[/bold yellow]\n"
    )

    # Play each hand - graph handles one complete hand per invocation
    for hand_num in range(1, total_hands + 1):
        console.print(f"[dim]Playing hand {hand_num}/{total_hands}...[/dim]")

        # Start new hand in PokerKit (handles blinds, dealing)
        if hand_num > 1:
            adapter.start_new_hand()

        # Invoke graph once - it processes entire hand
        try:
            await graph.ainvoke({"messages": []})
        except Exception as e:
            console.print(f"[red]Error playing hand {hand_num}: {e}[/red]")
            raise

        console.print("")  # Blank line between hands

    # Game over - render results
    clear_screen()

    player_names = [a.name for a in config.agents]
    stacks = dict(enumerate(adapter._engine.stacks))

    history = adapter.get_game_history()
    starting_stack = adapter.starting_stack
    render_game_summary(history, stacks, player_names, starting_stack)

    # Determine winner
    winner = max(stacks.items(), key=lambda x: x[1])[0]
    console.print(
        f"\n[bold yellow]GAME WINNER: {player_names[winner]} 🏆[/bold yellow]"
    )

    # Save game log
    log_file = save_game_log(adapter)
    console.print(f"\n[dim]Game log saved to: {log_file}[/dim]")


def main():
    """Main entry point."""
    try:
        asyncio.run(run_game())
    except KeyboardInterrupt:
        console.print("\n[yellow]Game cancelled.[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Game error: {e}[/red]")
        raise


if __name__ == "__main__":
    main()
