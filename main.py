"""Main entry point for the AI poker game."""

import dotenv

from src.graph.runner import main

if __name__ == "__main__":
    dotenv.load_dotenv()
    main()
