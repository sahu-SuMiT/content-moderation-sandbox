"""
FastAPI application for the Content Moderation Sandbox environment.

Uses OpenEnv's create_app with a singleton factory pattern:
- create_app() provides full spec compliance (all standard endpoints)
- The singleton factory ensures state persists between reset/step HTTP calls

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

# ── Singleton Factory ──
# OpenEnv's HTTP handler calls env_factory() on EVERY request.
# We need state to persist between reset() and step() calls,
# so we always return the SAME environment instance.
_singleton_env = None


def _get_singleton_env():
    """Return the singleton ContentModerationEnvironment instance."""
    global _singleton_env
    if _singleton_env is None:
        _singleton_env = ContentModerationEnvironment()
    return _singleton_env


# Use OpenEnv's standard create_app with our singleton factory
# This gives us full spec compliance (all standard endpoints)
# while maintaining state persistence across HTTP calls
app = create_app(
    env=_get_singleton_env,  # Singleton factory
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
