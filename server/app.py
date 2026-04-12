"""
FastAPI application for the Content Moderation Sandbox environment.

Uses OpenEnv's create_app with the standard factory pattern to ensure
full spec compliance with the validators. The environment class is
passed as the factory callable.

Usage:
    uvicorn server.app:app --host 0.0.0.0 --port 7860
"""

import os
import sys
from pathlib import Path

# Ensure project root is on sys.path for model imports
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from openenv.core.env_server.http_server import create_app

try:
    from models import ModerationAction, ModerationObservation
except ImportError:
    from models import ModerationAction, ModerationObservation

from .content_moderation_environment import ContentModerationEnvironment

# Use OpenEnv's standard create_app with factory pattern
# This ensures full spec compliance (proper /reset, /step, /state, /health, /schema endpoints)
app = create_app(
    env=ContentModerationEnvironment,  # Factory: class is callable
    action_cls=ModerationAction,
    observation_cls=ModerationObservation,
    env_name="content_moderation_sandbox",
)


def main(host: str = "0.0.0.0", port: int = 7860):
    """Entry point for direct execution."""
    import uvicorn
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
