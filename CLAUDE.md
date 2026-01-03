# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Purpose

Poker2 is a **simulation framework for testing agent orchestration and poker engine integration**.

LLM agents generate constrained actions and narrative reasoning for demonstration purposes. **Strategic correctness is not the goal** - the focus is on:
- Clean architecture and separation of concerns
- Proper poker engine integration via PokerKit
- Agent state machine orchestration via LangGraph
- Structured logging and debugging

## Project Overview

Poker2 is a CLI Texas Hold'em poker game where multiple AI agents powered by LLMs play against each other. Built with:
- **LangGraph** - Agent orchestration via state machines
- **PokerKit** - Poker game engine
- **OpenRouter** - Unified LLM API access
- **Rich** - Terminal UI

## Development Commands

```bash
# Install dependencies
uv sync

# Lint and format
make lint          # Run ruff check
make format        # Format with ruff
make fix           # Fix linting + format

# Run tests (scenarios 1-9 or 'quick')
uv run test.py 1   # Run specific test scenario
make test          # Run all tests

# Run the game
uv run python main.py
```

## Architecture

```
main.py → runner.py → LangGraph → PokerGameAdapter → PokerKit
                              ↓
                    OpenRouterPokerClient (LLM)
                              ↓
                      AI Personalities
```

**Key flow**: `runner.py` loads config, compiles the LangGraph state machine, and invokes it. The `game_loop_node` in `nodes.py` drives each hand, using `PokerGameAdapter` to interface with PokerKit. Each player turn calls `OpenRouterPokerClient` which queries an LLM with a formatted prompt based on their personality.

**Critical files**:
- [graph/nodes.py](src/graph/nodes.py) - Core game logic (`game_loop_node`, `showdown_node`)
- [graph/state.py](src/graph/state.py) - `PokerState` TypedDict schema
- [graph/engine_adapter.py](src/graph/engine_adapter.py) - PokerKit bridge
- [agents/openrouter_client.py](src/agents/openrouter_client.py) - LLM decision-making
- [config/personalities.py](src/config/personalities.py) - AI personality definitions

## Configuration

- `config.yaml` - Game settings (hands, chips, blinds, agents)
- `.env` - Required: `OPENROUTER_API_KEY` (copy from `.env.example`)
