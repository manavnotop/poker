"""Console display utilities."""

from typing import Optional

from rich.console import Console
from rich.panel import Panel
from rich.text import Text

console = Console()


def clear_screen() -> None:
    """Clear the terminal screen."""
    console.clear()


def print_message(message: str, style: str = "white") -> None:
    """Print a message to the console.

    Args:
        message: Message to print
        style: Rich style to use
    """
    console.print(message, style=style)


def print_error(message: str) -> None:
    """Print an error message.

    Args:
        message: Error message to print
    """
    console.print(f"[bold red]ERROR:[/bold red] {message}")


def print_info(message: str) -> None:
    """Print an info message.

    Args:
        message: Info message to print
    """
    console.print(f"[bold blue]INFO:[/bold blue] {message}")


def print_success(message: str) -> None:
    """Print a success message.

    Args:
        message: Success message to print
    """
    console.print(f"[bold green]SUCCESS:[/bold green] {message}")


def print_action(player_name: str, action: str, amount: Optional[int] = None) -> None:
    """Print an action that was taken.

    Args:
        player_name: Name of the player
        action: Action taken
        amount: Amount bet/raised (if applicable)
    """
    if amount:
        console.print(
            f"[cyan]{player_name}[/cyan] [bold]{action}[/bold]s [green]${amount}[/green]"
        )
    else:
        console.print(f"[cyan]{player_name}[/cyan] [bold]{action}[/bold]s")


def print_winner(winner_name: str, amount: int) -> None:
    """Print winner information.

    Args:
        winner_name: Name of the winner
        amount: Amount won
    """
    console.print(
        f"[bold yellow]🏆 {winner_name}[/bold yellow] wins [green]${amount}[/green]!"
    )


def print_game_over(winner_name: Optional[str] = None) -> None:
    """Print game over message.

    Args:
        winner_name: Name of the overall winner (if any)
    """
    panel = Panel(
        Text("GAME OVER", justify="center", style="bold yellow"),
        subtitle="Thanks for playing!",
        style="bold magenta",
    )
    console.print(panel)

    if winner_name:
        console.print(f"\n[bold yellow]Overall Winner: {winner_name}[/bold yellow]")
