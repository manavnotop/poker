"""Configuration management for the poker game."""

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field


class GameConfig(BaseModel):
    """Game configuration."""

    hands_to_play: Literal[1, 3, 5] = 3
    starting_stack: int = 2000
    small_blind: int = 10
    big_blind: int = 20


class AgentConfig(BaseModel):
    """Agent configuration for an AI or human player."""

    name: str
    is_human: bool = False
    model: str | None = None  # OpenRouter model ID
    personality: str | None = None  # Personality config key
    position: int = 0


class PersonalityConfig(BaseModel):
    """Personality configuration for AI agents."""

    system_prompt: str = ""


class Config(BaseModel):
    """Main configuration class."""

    game: GameConfig = Field(default_factory=GameConfig)
    agents: list[AgentConfig] = Field(default_factory=list)
    personalities: dict[str, PersonalityConfig] = Field(default_factory=dict)


def load_config(config_path: Path | None = None) -> Config:
    """Load configuration from YAML file."""
    if config_path is None:
        config_path = Path(__file__).parent.parent.parent / "config.yaml"

    if not config_path.exists():
        return Config()

    with open(config_path) as f:
        data = yaml.safe_load(f) or {}

    return Config(**data)


def save_config(config: Config, config_path: Path | None = None) -> None:
    """Save configuration to YAML file."""
    if config_path is None:
        config_path = Path(__file__).parent.parent.parent / "config.yaml"

    with open(config_path, "w") as f:
        yaml.dump(config.model_dump(mode="python"), f, default_flow_style=False)
