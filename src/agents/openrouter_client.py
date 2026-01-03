"""OpenRouter client for poker AI agents.

Simplified version without unused tool bindings.
"""

import os
import re
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.output_parsers import PydanticOutputParser
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field, ValidationError


class PokerActionOutput(BaseModel):
    """Structured output for poker action."""

    reasoning: str = Field(..., description="Brief reasoning for action")
    action: Literal["fold", "check", "call", "bet", "raise"] = Field(
        ..., description="The action to take"
    )
    amount: int | None = Field(None, description="Bet/raise amount")


class OpenRouterPokerClient:
    """OpenRouter client for poker decisions."""

    def __init__(
        self,
        model: str = "anthropic/claude-3.5-sonnet",
        personality: str | None = None,
    ):
        base_url = "https://openrouter.ai/api/v1"
        api_key = os.environ.get("OPENROUTER_API_KEY")

        if not api_key:
            raise ValueError("OPENROUTER_API_KEY not set")

        self.client = ChatOpenAI(
            model=model,
            base_url=base_url,
            api_key=api_key,
            temperature=0.7,
        )
        self.personality = personality
        self.parser = PydanticOutputParser(pydantic_object=PokerActionOutput)

    def format_system_prompt(self, player_name: str) -> str:
        """Format system prompt with personality."""
        from src.config.personalities import get_personality_prompt

        base = f"""You are {player_name}, a Texas Hold'em poker player.
Your goal is to make optimal decisions based on the game state.

IMPORTANT: Your reasoning must be based on YOUR actual hole cards shown in the game state.
Do not claim to have hands you don't have."""

        if self.personality:
            personality_prompt = get_personality_prompt(self.personality)
            base += f"\n\n{personality_prompt}"

        base += """
Return your decision as a JSON object with reasoning, action, and amount.
The action must be one of: fold, check, call, bet, raise."""

        return base

    async def decide(
        self,
        game_state: str,
        legal_actions: list[str],
        player_name: str,
    ) -> PokerActionOutput:
        """Get AI decision for poker action."""
        system_prompt = self.format_system_prompt(player_name)

        user_content = f"""
Game State:
{game_state}

Legal Actions: {", ".join(legal_actions)}

Respond with a valid action from the legal actions list.
Format your response as JSON matching the specified schema.
"""
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_content),
        ]

        response = await self.client.ainvoke(messages)

        # Parse with recovery
        game_state_dict = self._parse_game_state_from_prompt(game_state)
        result = self._parse_with_recovery(
            response.content, legal_actions, game_state_dict
        )

        # Validate action is legal
        if result.action not in legal_actions:
            # Try semantic mapping
            if result.action == "bet" and "raise" in legal_actions:
                result = PokerActionOutput(
                    reasoning="Bet mapped to raise",
                    action="raise",
                    amount=result.amount,
                )
            elif result.action == "raise" and "bet" in legal_actions:
                result = PokerActionOutput(
                    reasoning="Raise mapped to bet",
                    action="bet",
                    amount=result.amount,
                )
            else:
                result = self._deterministic_fallback(legal_actions, game_state_dict)

        return result

    def _parse_game_state_from_prompt(self, prompt: str) -> dict:
        """Extract key game state info from prompt for fallback decisions."""
        state = {"to_call": 0, "min_raise": None, "pot": 0}

        to_call_match = re.search(r"To Call:\s*(\d+)", prompt)
        if to_call_match:
            state["to_call"] = int(to_call_match.group(1))

        min_raise_match = re.search(r"Min Raise:\s*(\d+)", prompt)
        if min_raise_match:
            state["min_raise"] = int(min_raise_match.group(1))

        pot_match = re.search(r"Pot:\s*(\d+)", prompt)
        if pot_match:
            state["pot"] = int(pot_match.group(1))

        return state

    def _parse_with_recovery(
        self,
        response_content: str,
        legal_actions: list[str],
        game_state: dict,
    ) -> PokerActionOutput:
        """Parse with 2-stage recovery."""
        # Direct Pydantic parse
        try:
            return self.parser.parse(response_content)
        except ValidationError:
            pass

        # Regex extraction
        extracted = self._extract_from_raw_text(response_content)
        if extracted:
            if extracted.action in legal_actions:
                return extracted
            if extracted.action == "bet" and "raise" in legal_actions:
                return PokerActionOutput(
                    action="raise",
                    amount=extracted.amount,
                    reasoning="Bet mapped to raise",
                )
            if extracted.action == "raise" and "bet" in legal_actions:
                return PokerActionOutput(
                    action="bet",
                    amount=extracted.amount,
                    reasoning="Raise mapped to bet",
                )

        # Fallback
        return self._deterministic_fallback(legal_actions, game_state)

    def _extract_from_raw_text(self, text: str) -> PokerActionOutput | None:
        """Extract action from raw LLM response text."""
        try:
            # Try JSON
            json_match = re.search(r'\{[^{}]*"action"[^{}]*"reasoning"[^{}]*\}', text)
            if json_match:
                data = eval(json_match.group())
                reasoning = data.get("reasoning", "Extracted from raw response")
                if isinstance(reasoning, list):
                    reasoning = " ".join(reasoning)
                return PokerActionOutput(
                    action=data.get("action", "check"),
                    amount=data.get("amount"),
                    reasoning=reasoning,
                )

            # Field-by-field extraction
            action_match = re.search(r'"action"\s*:\s*"(\w+)"', text)
            if action_match:
                action = action_match.group(1).lower()
                if action not in ("fold", "check", "call", "bet", "raise"):
                    return None

                amount_match = re.search(r'"amount"\s*:\s*(\d+)', text)
                amount = int(amount_match.group(1)) if amount_match else None

                return PokerActionOutput(
                    action=action,
                    amount=amount if action in ("bet", "raise") else None,
                    reasoning="Extracted from raw response",
                )
        except (SyntaxError, ValueError, AttributeError):
            pass

        return None

    def _deterministic_fallback(
        self,
        legal_actions: list[str],
        game_state: dict,
    ) -> PokerActionOutput:
        """Deterministic fallback - prefer least aggressive action."""
        to_call = game_state.get("to_call", 0)
        min_raise = game_state.get("min_raise")

        # No bet to call - prefer check
        if to_call == 0:
            if "check" in legal_actions:
                return PokerActionOutput(
                    action="check", amount=None, reasoning="No bet to call - checking"
                )
            if "call" in legal_actions:
                return PokerActionOutput(
                    action="call", amount=None, reasoning="No bet to call - calling"
                )
            if "raise" in legal_actions and min_raise:
                return PokerActionOutput(
                    action="raise",
                    amount=min_raise,
                    reasoning="No bet to call - raising",
                )
        else:
            # Facing a bet
            if "raise" in legal_actions and min_raise:
                return PokerActionOutput(
                    action="raise",
                    amount=min_raise,
                    reasoning="Facing bet - raising minimum",
                )
            if "call" in legal_actions:
                return PokerActionOutput(
                    action="call", amount=to_call, reasoning="Facing bet - calling"
                )

        # Last resort
        if "fold" in legal_actions:
            return PokerActionOutput(
                action="fold", amount=None, reasoning="Last resort fallback"
            )
        if "check" in legal_actions:
            return PokerActionOutput(
                action="check", amount=None, reasoning="No valid action - checking"
            )

        return PokerActionOutput(
            action="fold", amount=None, reasoning="No valid action - folding"
        )
