"""Configuration management."""

from .personalities import (
    PERSONALITIES,
    get_available_personalities,
    get_personality_prompt,
)
from .settings import AgentConfig, Config, GameConfig, load_config

__all__ = [
    "Config",
    "AgentConfig",
    "GameConfig",
    "load_config",
    "PERSONALITIES",
    "get_personality_prompt",
    "get_available_personalities",
]
