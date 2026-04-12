"""
FastAPI application for the Content Moderation Sandbox environment.

Creates an HTTP server that exposes the ContentModerationEnvironment
over HTTP and WebSocket endpoints, compatible with OpenEnv clients.

Endpoints:
    - POST /reset: Reset the environment with a task
    - POST /step: Execute a moderation action
    - GET /state: Get current environment state
    - GET /health: Health check
    - WS /ws: WebSocket for persistent sessions

Usage:
    uvicorn server.app:app --host 0.0.0.0 --port 8000
"""

try:
    from openenv.core.env_server.http_server import create_app
except Exception as e:
    raise ImportError(
        "openenv is required. Install with: pip install openenv-core[core]"
    ) from e

try:
    from models import ModerationAction, ModerationObservation
except ImportError:
    import sys
    from pathlib import Path

    project_root = Path(__file__).resolve().parent.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    from models import ModerationAction, ModerationObservation

from .content_moderation_environment import ContentModerationEnvironment


app = create_app(
    ContentModerationEnvironment,
    ModerationAction,
    ModerationObservation,
    env_name="content_moderation_sandbox",
    max_concurrent_envs=1,
)


def main(host: str = "0.0.0.0", port: int = 8000):
    """Entry point for direct execution."""
    import uvicorn
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    main(port=args.port)
