"""Human input handling for poker game."""

from typing import Optional

from rich.box import ROUNDED
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.text import Text

from .display import print_error

console = Console()


def get_human_action(
    legal_actions: list[str],
    pot_odds: Optional[float] = None,
    min_bet: Optional[int] = None,
    min_raise: Optional[int] = None,
) -> dict:
    """Get human player action via CLI.

    Args:
        legal_actions: List of legal actions
        pot_odds: Current pot odds
        min_bet: Minimum bet amount
        min_raise: Minimum raise amount

    Returns:
        Dictionary with action, amount, and reasoning
    """
    # Build action menu
    action_map = {
        "f": "fold",
        "fold": "fold",
        "x": "check",
        "check": "check",
        "c": "call",
        "call": "call",
        "b": "bet",
        "bet": "bet",
        "r": "raise",
        "raise": "raise",
        "a": "all_in",
        "all_in": "all_in",
        "allin": "all_in",
    }

    # Get valid actions only
    valid_actions = [a for a in legal_actions if a in action_map.values()]

    if not valid_actions:
        print_error("No valid actions available!")
        return {"action": "check", "amount": None, "reasoning": "No choices"}

    # Build prompt
    prompt_parts = []
    for action in valid_actions:
        if action == "fold":
            prompt_parts.append("[F]old")
        elif action == "check":
            prompt_parts.append("[C]heck")
        elif action == "call":
            prompt_parts.append("[C]all")
        elif action == "bet":
            prompt_parts.append("[B]et")
        elif action == "raise":
            prompt_parts.append("[R]aise")
        elif action == "all_in":
            prompt_parts.append("[A]ll-in")

    prompt = " | ".join(prompt_parts)

    # Show pot odds info
    if pot_odds is not None:
        ratio = (1 - pot_odds) / pot_odds if pot_odds > 0 else 0
        console.print(f"\n[dim]Pot odds: {pot_odds:.1%} ({ratio:.1f}:1)[/dim]")

    # Get action
    while True:
        choice = Prompt.ask(f"\n[bold yellow]Your action:[/bold yellow] {prompt}")

        if not choice:
            continue

        choice_lower = choice.lower()

        # Check if it's a valid action key
        if choice_lower in action_map:
            action = action_map[choice_lower]
            if action in valid_actions:
                break
            else:
                print_error(
                    f"Action '{action}' is not valid right now. Valid: {valid_actions}"
                )
                continue

        # Check if full action name was typed
        if choice_lower in valid_actions:
            action = choice_lower
            break

        print_error(f"Invalid action '{choice}'. Please choose: {prompt}")
        continue

    # Get amount for bet/raise
    amount = None
    if action in ("bet", "raise", "all_in"):
        if action == "all_in":
            amount = None  # Will be calculated from stack
        elif action == "bet" and min_bet:
            amount = _get_bet_amount(min_bet)
        elif action == "raise" and min_raise:
            amount = _get_bet_amount(min_raise)

    return {
        "action": action,
        "amount": amount,
        "reasoning": f"Human player chose {action}" + (f" ${amount}" if amount else ""),
    }


def _get_bet_amount(min_amount: int) -> int:
    """Get bet amount from user.

    Args:
        min_amount: Minimum bet amount

    Returns:
        Bet amount
    """
    while True:
        try:
            amount_str = Prompt.ask(f"[bold]Bet amount (min ${min_amount}):[/bold] ")

            if not amount_str:
                continue

            amount = int(amount_str.replace("$", "").replace(",", ""))

            if amount < min_amount:
                print_error(f"Minimum bet is ${min_amount}")
                continue

            return amount

        except ValueError:
            print_error("Please enter a valid number")
            continue


def confirm_action(action: str, amount: Optional[int] = None) -> bool:
    """Confirm an action with the user.

    Args:
        action: Action being taken
        amount: Bet/raise amount (if applicable)

    Returns:
        True if confirmed, False if cancelled
    """
    if amount:
        confirm = Prompt.ask(
            f"\n[yellow]Confirm: {action} ${amount}? (y/n)[/yellow]",
            default="y",
        )
    else:
        confirm = Prompt.ask(
            f"\n[yellow]Confirm: {action}? (y/n)[/yellow]",
            default="y",
        )

    return confirm.lower() in ("y", "yes")


def get_human_name() -> str:
    """Get human player's name.

    Returns:
        Player name
    """
    return Prompt.ask("[bold]Enter your name:[/bold]", default="Hero")


def select_hand_count() -> int:
    """Let user select number of hands to play.

    Returns:
        Number of hands (3 or 5)
    """
    console.print("\n[bold]Select number of hands to play:[/bold]")
    console.print("  [1] 3 hands (quick game)")
    console.print("  [2] 5 hands (longer game)")

    while True:
        choice = Prompt.ask("\n[bold]Your choice:[/bold]", default="1")

        if choice in ("1", "3"):
            return 3
        elif choice in ("2", "5"):
            return 5
        else:
            print_error("Please enter 1 or 2")
            continue


def show_welcome() -> None:
    """Display welcome message."""
    welcome = Panel(
        Text(
            "╔═══════════════════════════════════════════╗\n"
            "║     TEXAS HOLD'EM POKER WITH AI AGENTS    ║\n"
            "║         Powered by OpenRouter LLMs        ║\n"
            "╚═══════════════════════════════════════════╝",
            justify="center",
            style="bold yellow",
        ),
        style="cyan",
        box=ROUNDED,
    )
    console.print(welcome)
    console.print("\n[dim]Press Ctrl+C to quit at any time[/dim]\n")


def show_hand_start(hand_number: int, total_hands: int) -> None:
    """Show hand start message.

    Args:
        hand_number: Current hand number
        total_hands: Total hands to play
    """
    console.print(f"\n[bold cyan]═══ Hand {hand_number}/{total_hands} ═══[/bold cyan]")


def show_game_summary(results: dict) -> None:
    """Show final game summary.

    Args:
        results: Game results dictionary
    """
    console.print("\n[bold]Final Standings:[/bold]")

    payoffs = results.get("payoffs", {})
    player_names = results.get("player_names", [])

    sorted_players = sorted(payoffs.items(), key=lambda x: x[1], reverse=True)

    for rank, (player_id, chips) in enumerate(sorted_players, 1):
        name = (
            player_names[player_id]
            if player_id < len(player_names)
            else f"Player {player_id}"
        )
        if chips > 0:
            console.print(f"  {rank}. {name}: +${chips}")
        elif chips < 0:
            console.print(f"  {rank}. {name}: -${abs(chips)}")
        else:
            console.print(f"  {rank}. {name}: even")
