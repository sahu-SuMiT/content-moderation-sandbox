"""
FastAPI application for the Content Moderation Sandbox environment.

Uses a singleton environment instance so state persists across HTTP calls
(reset → step → step → submit). The OpenEnv framework's create_app creates
a new env per request, which doesn't work for stateful multi-step episodes.

Usage:
    uvicorn server.app:app --host 0.0.0.0 --port 7860
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Any, Dict, Optional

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

# ── Singleton persistent environment ──
_env = ContentModerationEnvironment()

# ── Request models ──
class ResetRequest(BaseModel):
    task_id: Optional[str] = None
    seed: Optional[int] = None
    episode_id: Optional[str] = None

class ActionRequest(BaseModel):
    action: Dict[str, Any]

# ── FastAPI App ──
app = FastAPI(
    title="Content Moderation Sandbox",
    description="Trust & Safety Content Moderation environment for OpenEnv",
    version="1.0.0",
)


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "healthy"}


@app.post("/reset", tags=["Environment Control"])
async def reset(request: ResetRequest = None):
    """Reset the environment and return the initial flat observation."""
    if request is None:
        request = ResetRequest()

    task_id = request.task_id or "keyword_moderation"
    observation = _env.reset(task_id=task_id, episode_id=request.episode_id)

    # Return flat dict — inference.py reads obs.get("task_id"), obs.get("done"), etc.
    return observation.model_dump()


@app.post("/step", tags=["Environment Control"])
async def step(request: ActionRequest):
    """Execute an action and return the flat observation."""
    action_data = request.action

    try:
        action = ModerationAction(**action_data)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Invalid action: {e}")

    observation = _env.step(action)

    # Return flat dict — inference.py reads obs.get("reward"), obs.get("done"), etc.
    return observation.model_dump()


@app.get("/state", tags=["State Management"])
async def get_state():
    state = _env.state
    return {"episode_id": state.episode_id, "step_count": state.step_count}


@app.get("/metadata", tags=["Environment Info"])
async def metadata():
    return {
        "name": "content_moderation_sandbox",
        "version": "1.0.0",
        "tasks": ["keyword_moderation", "ban_evasion_detection", "copyright_dispute"],
    }


@app.get("/schema", tags=["Schema"])
async def schema():
    return {
        "action": ModerationAction.model_json_schema(),
        "observation": ModerationObservation.model_json_schema(),
    }


def main(host: str = "0.0.0.0", port: int = 7860):
    import uvicorn
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
