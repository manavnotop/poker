"""Table rendering for poker game."""

from typing import Any

from rich.align import Align
from rich.box import ROUNDED
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

console = Console()

# Card formatting constants
SUIT_SYMBOLS = {"hearts": "♥", "diamonds": "♦", "clubs": "♣", "spades": "♠"}
SUIT_COLORS = {"hearts": "red", "diamonds": "red", "clubs": "cyan", "spades": "cyan"}
PHASE_COLORS = {
    "preflop": "yellow",
    "flop": "cyan",
    "turn": "magenta",
    "river": "red",
}


def format_card(card: str) -> str:
    """Format a card with suit symbol and color.

    Args:
        card: Card string like 'Ah', 'Kd', '10s', etc.

    Returns:
        Rich formatted card string with color and symbol.
    """
    if not card:
        return ""

    # Parse rank and suit
    card = card.strip()
    if len(card) < 2:
        return card

    rank = card[:-1].upper()
    suit_char = card[-1].lower()

    # Map suit character to full name
    suit_map = {"h": "hearts", "d": "diamonds", "c": "clubs", "s": "spades"}
    suit = suit_map.get(suit_char, "hearts")

    symbol = SUIT_SYMBOLS.get(suit, suit_char)
    color = SUIT_COLORS.get(suit, "white")

    return f"[{color}]{rank}{symbol}[/{color}]"


def format_cards(cards: list[str]) -> str:
    """Format a list of cards with colors and symbols.

    Args:
        cards: List of card strings.

    Returns:
        Space-separated formatted card strings.
    """
    if not cards:
        return ""
    return " ".join(format_card(c) for c in cards)


def render_table(state: dict[str, Any]) -> None:
    """Render the poker table to the console.

    Args:
        state: Game state dictionary
    """
    # Add game info header
    hand = state.get("hand_number", 1)
    total_hands = state.get("total_hands_to_play", 3)
    pot = state.get("pot", 0)
    round_phase = state.get("round_phase", "preflop").upper()
    community_cards = state.get("community_cards", [])

    # Format community cards
    if community_cards:
        card_str = " ".join(f"[{c}]" for c in community_cards)
    else:
        card_str = "No cards yet"

    # Create header panel
    header = f"TEXAS HOLD'EM - Hand {hand}/{total_hands} | {round_phase}"
    header_panel = Panel(
        Align.center(Text(header, style="bold yellow")),
        style="dim",
        box=ROUNDED,
    )
    console.print(header_panel)

    # Create pot display
    pot_text = f"Pot: ${pot}"
    console.print(f"\n[bold white]{pot_text}[/bold white]\n")

    # Create player table
    player_table = Table(show_header=False, show_edge=True, box=ROUNDED, expand=True)
    player_table.add_column("Seat", width=8, style="cyan")
    player_table.add_column("Name", width=15, style="green")
    player_table.add_column("Stack", width=12, style="magenta")
    player_table.add_column("Cards", width=12)
    player_table.add_column("Status", width=12, style="yellow")

    player_names = state.get("player_names", [])
    player_stacks = state.get("player_stacks", {})
    player_hole_cards = state.get("player_hole_cards", {})
    player_status = state.get("player_status", {})
    player_is_human = state.get("player_is_human", {})
    current_player = state.get("current_player")

    for i, name in enumerate(player_names):
        # Determine seat marker
        if i == current_player:
            seat = "►"
        else:
            seat = str(i + 1)

        # Format stack
        stack = f"${player_stacks.get(i, 0)}"

        # Format cards
        cards = player_hole_cards.get(i)
        if cards:
            card_str = " ".join(f"[{c}]" for c in cards)
        else:
            card_str = ""

        # Format status
        status = player_status.get(i, "unknown").upper()

        # Add human indicator
        if player_is_human.get(i, False):
            name = f"{name} (YOU)"

        # Style based on status
        if status == "ACTIVE":
            status_style = "green"
        elif status == "FOLDED":
            status_style = "red"
        elif status == "ALL_IN":
            status_style = "yellow bold"
        else:
            status_style = "white"

        player_table.add_row(
            f"[bold]{seat}[/bold]",
            name,
            stack,
            card_str,
            f"[{status_style}]{status}[/{status_style}]",
        )

    console.print(player_table)

    # Show community cards if any
    if community_cards:
        board_panel = Panel(
            f"Board: {' '.join(f'[{c}]' for c in community_cards)}",
            style="blue",
            box=ROUNDED,
        )
        console.print(board_panel)

    # Show last action if any
    last_action = state.get("last_action")
    if last_action:
        player_id, action = last_action
        player_name = (
            player_names[player_id] if player_id < len(player_names) else "Unknown"
        )
        console.print(f"\n[dim]Last action: {player_name} {action}[/dim]")


def render_action_log(actions: list[dict]) -> None:
    """Render the action log.

    Args:
        actions: List of action dictionaries
    """
    if not actions:
        return

    console.print("\n[bold]Action Log:[/bold]")

    for action in actions[-10:]:  # Show last 10 actions
        player = action.get("player_name", "Unknown")
        action_type = action.get("action", "")
        amount = action.get("amount")
        round_phase = action.get("round", "")

        if amount:
            console.print(f"  {player} {action_type} ${amount} ({round_phase})")
        else:
            console.print(f"  {player} {action_type} ({round_phase})")


def render_legal_actions(legal_actions: list[str]) -> str:
    """Render legal actions as a prompt string.

    Args:
        legal_actions: List of legal action names

    Returns:
        Formatted prompt string
    """
    action_map = {
        "fold": ("F", "Fold"),
        "check": ("X", "Check"),
        "call": ("C", "Call"),
        "bet": ("B", "Bet"),
        "raise": ("R", "Raise"),
        "all_in": ("A", "All-in"),
    }

    parts = []
    for action in legal_actions:
        if action in action_map:
            key, name = action_map[action]
            parts.append(f"[{key}]{name}[/{key}]")

    return " | ".join(parts)


def render_ai_thinking(agent_name: str, thinking: str) -> None:
    """Render AI thinking process.

    Args:
        agent_name: Name of the AI agent
        thinking: Thinking text
    """
    panel = Panel(
        thinking,
        title=f"{agent_name} is thinking...",
        style="cyan",
        box=ROUNDED,
    )
    console.print(panel)


def render_hand_start(
    hand_number: int,
    total_hands: int,
    player_names: list[str],
    button_idx: int,
    sb_idx: int,
    bb_idx: int,
) -> None:
    """Render new hand announcement.

    Args:
        hand_number: Current hand number
        total_hands: Total hands to play
        player_names: List of player names
        button_idx: Index of button player
        sb_idx: Index of small blind
        bb_idx: Index of big blind
    """
    console.print("\n" + "=" * 60)
    console.print(
        f"[bold yellow]═══ HAND {hand_number}/{total_hands} ═══[/bold yellow]"
    )
    console.print("=" * 60)

    # Show positions
    position_info = []
    for i, name in enumerate(player_names):
        if i == button_idx:
            position_info.append(f"{name} (BTN)")
        elif i == sb_idx:
            position_info.append(f"{name} (SB)")
        elif i == bb_idx:
            position_info.append(f"{name} (BB)")
        else:
            position_info.append(name)

    console.print(f"[dim]Positions: {', '.join(position_info)}[/dim]")
    console.print("")


def render_street_complete(phase: str, community_cards: list[str], pot: int) -> None:
    """Render street completion with community cards.

    Args:
        phase: Current betting phase
        community_cards: Community cards on board
        pot: Current pot size
    """
    phase_display = phase.upper()
    phase_color = PHASE_COLORS.get(phase.lower(), "white")

    console.print(f"\n[bold {phase_color}]─── {phase_display} ───[/bold {phase_color}]")

    if community_cards:
        cards_str = " ".join(format_card(c) for c in community_cards)
        console.print(f"[bold]Board:[/bold] {cards_str}")

    console.print(f"[bold]Pot:[/bold] ${pot}")
    console.print("")


def render_action(
    player_name: str, action: str, amount: int | None, reasoning: str, phase: str
) -> None:
    """Render a player action with reasoning.

    Args:
        player_name: Name of the player
        action: Action taken (fold, check, bet, call, raise)
        amount: Amount bet/raised (if applicable)
        reasoning: Player's reasoning
        phase: Current betting phase
    """
    # Format action string
    if action in ("bet", "raise") and amount:
        action_str = f"[bold yellow]{action}[/bold yellow] ${amount}"
    elif action == "call" and amount:
        action_str = f"[bold cyan]call[/bold cyan] ${amount}"
    elif action == "fold":
        action_str = "[bold red]fold[/bold red]"
    else:
        action_str = action

    console.print(f"► [bold]{player_name}[/bold] {action_str} [dim]({phase})[/dim]")

    if reasoning:
        # Truncate reasoning if too long
        if len(reasoning) > 200:
            reasoning = reasoning[:197] + "..."
        console.print(f'  [dim italic]"{reasoning}"[/dim italic]')


def render_showdown_result(
    hand_number: int,
    winners: list[int],
    payoffs: dict,
    hand_rankings: dict,
    community_cards: list[str],
    hole_cards: dict,
    player_names: list[str],
) -> None:
    """Render showdown results for a hand.

    Args:
        hand_number: Hand number
        winners: List of winning player indices
        payoffs: Dict of player_id -> net chip change
        hand_rankings: Dict of player_id -> hand info
        community_cards: Community cards
        hole_cards: Dict of player_id -> hole cards
        player_names: List of player names
    """
    console.print("\n" + "=" * 60)
    console.print(f"[bold yellow]═══ SHOWDOWN - HAND {hand_number} ═══[/bold yellow]")
    console.print("=" * 60)

    # Show community cards
    if community_cards:
        cards_str = " ".join(format_card(c) for c in community_cards)
        console.print(f"[bold]Board:[/bold] {cards_str}")

    # Show hole cards for all players who went to showdown
    console.print("")
    for pid, cards in hole_cards.items():
        if cards and len(cards) == 2:
            name = player_names[pid] if pid < len(player_names) else f"Player {pid}"
            cards_str = " ".join(format_card(c) for c in cards)
            ranking = hand_rankings.get(pid, {})
            hand_name = ranking.get("hand_name", "")
            if pid in winners:
                console.print(f"  [green]★ {name}: {cards_str} - {hand_name}[/green]")
            else:
                console.print(f"  [dim]  {name}: {cards_str} - {hand_name}[/dim]")

    # Show winners
    console.print("")
    for winner in winners:
        amount = payoffs.get(winner, 0)
        name = (
            player_names[winner] if winner < len(player_names) else f"Player {winner}"
        )
        console.print(f"  [bold yellow]★ Winner: {name} wins ${amount}[/bold yellow]")

    console.print("")


def render_showdown(results: dict) -> None:
    """Render showdown results.

    Args:
        results: Showdown results dictionary
    """
    winners = results.get("winners", [])
    payoffs = results.get("payoffs", {})
    hand_rankings = results.get("hand_rankings", {})

    if winners:
        for winner in winners:
            amount = payoffs.get(winner, 0)
            hand = hand_rankings.get(winner, "")
            console.print(f"\n[bold yellow]Winner:[/bold yellow] Player {winner + 1}")
            if amount:
                console.print(f"[green]Wins: ${amount}[/green]")
            if hand:
                console.print(f"[dim]Hand: {hand}[/dim]")


def render_game_summary(
    history: dict,
    final_stacks: dict,
    player_names: list[str],
    starting_stack: int = 2000,
) -> None:
    """Render complete game log after game ends.

    Args:
        history: Game history dictionary with 'actions' and 'hands' keys
        final_stacks: Final chip counts per player
        player_names: List of player names
        starting_stack: Starting chip count (default 2000)
    """
    console.print("\n" + "=" * 70)
    console.print(
        "[bold yellow]═══════════════════ FINAL RESULTS ═══════════════════[/bold yellow]"
    )
    console.print("=" * 70)

    hands = history.get("hands", [])
    actions = history.get("actions", [])

    if not hands:
        console.print("[dim]No hands were played.[/dim]")
        return

    # Calculate net change from final stacks vs starting stack (most reliable)
    # This is more accurate than summing payoffs from each hand
    cumulative_net_change: dict[int, int] = {}
    for pid, chips in final_stacks.items():
        cumulative_net_change[pid] = chips - starting_stack

    # Render each hand summary
    for hand_summary in hands:
        hand_num = hand_summary.get("hand_number", "?")
        pot = hand_summary.get("pot", 0)
        community = hand_summary.get("community_cards", [])
        winners = hand_summary.get("winners", [])
        payoffs = hand_summary.get("payoffs", {})
        hole_cards = hand_summary.get("hole_cards", {})

        console.print(f"\n[bold cyan]─── Hand {hand_num} ───[/bold cyan]")
        console.print(f"[bold]Pot:[/bold] ${pot}")

        if community:
            console.print(f"[bold]Board:[/bold] {format_cards(community)}")

        # Show hole cards for all players (at showdown)
        if hole_cards:
            console.print("")
            for pid, cards in hole_cards.items():
                if cards:
                    name = (
                        player_names[pid]
                        if pid < len(player_names)
                        else f"Player {pid}"
                    )
                    cards_str = format_cards(cards)
                    if pid in winners:
                        console.print(f"  [green]★ {name}: {cards_str}[/green]")
                    else:
                        console.print(f"  [dim]  {name}: {cards_str}[/dim]")

        # Show winner(s)
        for winner in winners:
            amount = payoffs.get(winner, 0)
            winner_name = (
                player_names[winner]
                if winner < len(player_names)
                else f"Player {winner}"
            )
            console.print(
                f"\n[bold yellow]★ Winner: {winner_name} wins ${amount}[/bold yellow]"
            )

        # Show actions for this hand
        hand_actions = [a for a in actions if a.get("hand") == hand_num]
        if hand_actions:
            console.print("\n[dim]Actions:[/dim]")
            for action in hand_actions:
                player = action.get("player_name", "Unknown")
                act = action.get("action", "")
                amount = action.get("amount")
                phase = action.get("phase", "")

                # Color code actions
                if act == "fold":
                    act_str = f"[red]{act}[/red]"
                elif act in ("bet", "raise"):
                    act_str = f"[yellow]{act}[/yellow]"
                elif act == "call":
                    act_str = f"[cyan]{act}[/cyan]"
                else:
                    act_str = act

                if amount:
                    console.print(
                        f"  {player} {act_str} ${amount} [dim]({phase})[/dim]"
                    )
                else:
                    console.print(f"  {player} {act_str} [dim]({phase})[/dim]")

    # Final standings table
    console.print("\n" + "=" * 70)
    console.print(
        "[bold yellow]═══════════════════ STANDINGS ═══════════════════[/bold yellow]"
    )
    console.print("=" * 70)

    standings_table = Table(show_header=True, show_edge=True, box=ROUNDED, expand=True)
    standings_table.add_column("Rank", width=6, style="cyan")
    standings_table.add_column("Player", width=15, style="green")
    standings_table.add_column("Chips", width=12, style="magenta")
    standings_table.add_column("Change", width=12, style="yellow")
    standings_table.add_column("Status", width=20)

    sorted_players = sorted(final_stacks.items(), key=lambda x: x[1], reverse=True)
    for rank, (pid, chips) in enumerate(sorted_players, 1):
        name = player_names[pid] if pid < len(player_names) else f"Player {pid}"
        # Use cumulative net change from payoffs, falling back to (chips - starting_stack) if not available
        net_change = cumulative_net_change.get(pid, chips - starting_stack)
        if net_change > 0:
            change_str = f"[green]+${net_change}[/green]"
            status = "Winner!"
        elif net_change < 0:
            change_str = f"[red]-${-net_change}[/red]"
            status = "Lost"
        else:
            change_str = "[dim]$0[/dim]"
            status = "Break even"

        standings_table.add_row(
            f"{rank}",
            name,
            f"${chips}",
            change_str,
            status,
        )

    console.print(standings_table)
    console.print("")
