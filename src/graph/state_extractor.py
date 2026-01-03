"""State extraction layer for PokerKit engine.

Separates state extraction logic from game logic for cleaner architecture.
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)

# Street index to name mapping
STREET_NAMES = {0: "preflop", 1: "flop", 2: "turn", 3: "river", 4: "showdown"}


class PokerStateExtractor:
    """Extracts and transforms PokerKit state to game state."""

    def __init__(self, engine: Any, player_names: list[str]):
        self.engine = engine
        self.player_names = player_names
        self._num_players = len(player_names)

    def extract(self) -> dict[str, Any]:
        """Extract complete game state in one method."""
        current_player = self._get_current_player()
        legal_actions = (
            self._get_legal_actions(current_player)
            if current_player is not None
            else []
        )

        positions = self._get_positions()
        player_stacks = self._get_all_stacks()

        return {
            "hand_number": getattr(self, "_current_hand", 1),
            "total_hands_to_play": getattr(self, "_total_hands", 3),
            "player_names": self.player_names,
            "player_models": getattr(self, "_ai_agents", {}),
            "starting_stack": getattr(self, "starting_stack", 2000),
            "small_blind": getattr(self, "small_blind", 10),
            "big_blind": getattr(self, "big_blind", 20),
            "round_phase": self._get_betting_round(),
            "dealer_position": positions["button_index"],
            "player_stacks": player_stacks,
            "player_hole_cards": self._get_all_hole_cards(),
            "player_status": self._get_all_statuses(),
            "player_bets": self._get_all_bets(),
            "pot": self._get_pot(),
            "side_pots": self._get_side_pots(),
            "community_cards": self._get_community_cards(),
            "current_player": current_player,
            "legal_actions": legal_actions,
            "to_call": self._get_call_amount(current_player)
            if current_player is not None
            else None,
            "min_raise": self._get_min_raise(),
            "max_raise": player_stacks.get(current_player)
            if current_player is not None
            else None,
            "pot_odds": self._get_pot_odds(current_player)
            if current_player is not None
            else None,
            "game_over": getattr(self, "_game_over", False),
            "winner": getattr(self, "_winner", None),
            "button_index": positions["button_index"],
            "sb_index": positions["sb_index"],
            "bb_index": positions["bb_index"],
            "position_label": self._get_position_label(current_player, positions)
            if current_player is not None
            else None,
        }

    def _get_current_player(self) -> int | None:
        """Get the current player to act."""
        try:
            if self.engine.status is False:
                return None
            return self.engine.actor_index
        except AttributeError as e:
            logger.error(f"Error getting current player: {e}")
            return None

    def _get_all_stacks(self) -> dict[int, int]:
        """Get stacks for all players directly from engine."""
        return dict(enumerate(self.engine.stacks))

    def _get_all_statuses(self) -> dict[int, str]:
        """Get statuses for all players."""
        result = {}
        hand_over = self.engine.status is False

        for i in range(self._num_players):
            try:
                stack = self.engine.stacks[i]
                if hand_over:
                    if stack == 0:
                        result[i] = "all_in"
                    else:
                        result[i] = "folded"
                else:
                    if stack == 0:
                        result[i] = "all_in"
                    else:
                        result[i] = "active"
            except (IndexError, AttributeError) as e:
                logger.debug(f"Error getting status for player {i}: {e}")
                result[i] = "active"
        return result

    def _get_all_hole_cards(self) -> dict[int, list[str] | None]:
        """Get hole cards for all players."""
        result = {}
        for i in range(self._num_players):
            try:
                cards = self.engine.hole_cards[i]
                if cards:
                    result[i] = [str(c) for c in cards]
                else:
                    result[i] = None
            except (KeyError, AttributeError) as e:
                logger.debug(f"Error getting hole cards for player {i}: {e}")
                result[i] = None
        return result

    def _get_all_bets(self) -> dict[int, int]:
        """Get current bets for all players directly from engine."""
        return dict(enumerate(self.engine.bets))

    def _get_community_cards(self) -> list[str]:
        """Get community cards directly from engine."""
        try:
            cards = self.engine.board_cards
            if cards:
                return [str(c) for c in cards]
            return []
        except AttributeError as e:
            logger.error(f"Error getting community cards: {e}")
            return []

    def _get_betting_round(self) -> str:
        """Get current betting round as string using street_index."""
        try:
            if self.engine.status is False:
                return "showdown"
            street_idx = self.engine.street_index
            return STREET_NAMES.get(street_idx, "preflop")
        except (AttributeError, IndexError) as e:
            logger.error(f"Error getting betting round: {e}")
            return "preflop"

    def _get_pot(self) -> int:
        """Get current pot amount directly from engine."""
        try:
            return self.engine.total_pot_amount
        except AttributeError as e:
            logger.error(f"Error getting pot: {e}")
            return 0

    def _get_side_pots(self) -> list[dict]:
        """Extract side pots from engine.

        Side pots occur when one or more players go all-in at different bet levels.
        """
        try:
            bets = list(self.engine.bets)

            # Find unique bet amounts (sorted)
            unique_bets = sorted(set(bets), reverse=True)
            side_pots = []

            # Calculate pots based on bet levels
            for i, bet_level in enumerate(unique_bets):
                # Players at this bet level
                players_at_level = [j for j, b in enumerate(bets) if b == bet_level]

                # Players who contributed more (for potential side pots)
                players_above = [j for j, b in enumerate(bets) if b > bet_level]

                if players_above and players_at_level:
                    # Calculate pot from players who bet more than this level
                    contribution = sum(
                        b - bet_level for j, b in enumerate(bets) if b > bet_level
                    )
                    # Add contributions from players at this level
                    contribution += sum(bet_level for _ in players_at_level)

                    side_pots.append(
                        {
                            "level": i + 1,
                            "amount": contribution,
                            "eligible_players": players_above + players_at_level,
                        }
                    )

            return side_pots
        except (AttributeError, IndexError) as e:
            logger.error(f"Error getting side pots: {e}")
            return []

    def _get_legal_actions(self, player_id: int) -> list[str]:
        """Get legal actions for a player as strings.

        Canonical action set:
        - fold: surrender hand (legal when to_call > 0)
        - check: pass without betting (legal when to_call == 0)
        - bet: first aggressive action into pot (legal when to_call == 0)
        - call: match existing bet (legal when to_call > 0)
        - raise: re-raise existing bet (legal when to_call > 0)
        """
        actions = []
        try:
            to_call = self._get_call_amount(player_id) or 0

            # Fold: only when facing a bet
            if to_call > 0 and self.engine.can_fold():
                actions.append("fold")

            # Check/Call
            if self.engine.can_check_or_call():
                if to_call == 0:
                    actions.append("check")
                # Call is only legal when facing a bet
                if to_call > 0:
                    actions.append("call")

            # Bet vs Raise distinction
            if self.engine.can_complete_bet_or_raise_to():
                if to_call == 0:
                    # First into pot - can only bet
                    actions.append("bet")
                else:
                    # Facing a bet - can only raise
                    actions.append("raise")
        except AttributeError as e:
            logger.error(f"Error getting legal actions for player {player_id}: {e}")
            actions = ["fold", "check", "call"]
        return actions

    def _get_call_amount(self, player_id: int) -> int | None:
        """Calculate the call amount for a player."""
        try:
            actor = self.engine.actor_index
            if actor is not None:
                highest = max(self.engine.bets)
                needed = highest - self.engine.bets[actor]
                return needed if needed > 0 else None
        except (AttributeError, IndexError) as e:
            logger.error(f"Error calculating call amount for player {player_id}: {e}")
        return None

    def _get_min_raise(self) -> int | None:
        """Calculate minimum raise amount (total bet) for PokerKit's complete_bet_or_raise_to.

        In no-limit poker, a minimum raise must be at least the size of the big blind
        or the previous bet, whichever is larger.
        """
        try:
            call_amount = self._get_call_amount(self._get_current_player())
            if call_amount is None:
                return None
            # Total bet for min raise = current highest bet + big blind
            # = call_amount + current_bet + big_blind
            highest_bet = max(self.engine.bets)
            min_total_bet = highest_bet + getattr(self, "big_blind", 20)
            return min_total_bet
        except (AttributeError, IndexError):
            return None

    def _get_pot_odds(self, player_id: int) -> float | None:
        """Calculate pot odds for a player."""
        try:
            call_amount = self._get_call_amount(player_id)
            if call_amount is None or call_amount == 0:
                return None
            pot = self._get_pot()
            if pot == 0:
                return None
            return call_amount / (pot + call_amount)
        except (AttributeError, ZeroDivisionError) as e:
            logger.error(f"Error calculating pot odds for player {player_id}: {e}")
            return None

    def _get_positions(self) -> dict[str, int]:
        """Calculate positions using engine's button_position."""
        try:
            button = self.engine.button_position % self._num_players
        except (AttributeError, TypeError):
            button = 0

        return {
            "button_index": button,
            "sb_index": (button + 1) % self._num_players,
            "bb_index": (button + 2) % self._num_players,
        }

    def _get_position_label(self, player_id: int, positions: dict[str, int]) -> str:
        """Get position label for player."""
        if player_id == positions["bb_index"]:
            return "BB"
        elif player_id == positions["sb_index"]:
            return "SB"
        elif player_id == positions["button_index"]:
            return "BTN"

        # Calculate distance from button
        dist = (player_id - positions["button_index"]) % self._num_players
        if dist == 1:
            return "UTG"
        elif dist == 2:
            return "UTG+1"
        elif dist == 3:
            return "MP1"
        elif dist == 4:
            return "MP2"
        else:
            return f"MP{dist - 2}"
