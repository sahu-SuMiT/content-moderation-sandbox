"""
Data models for the Trust & Safety Content Moderation Sandbox.

Defines the Action and Observation types using Pydantic, inheriting from
the OpenEnv base types for compatibility with the OpenEnv server framework.
"""

from typing import Any, Dict, List, Optional

from openenv.core.env_server.types import Action, Observation
from pydantic import Field, field_validator, model_validator


class ModerationAction(Action):
    """
    An action the agent can take to moderate content.

    Operations:
        - review_post: Select a post by ID to review in detail
        - approve_post: Mark a post as acceptable (no violation)
        - delete_post: Remove a post for ToS violation
        - warn_user: Issue a warning to a post's author
        - suspend_user: Suspend a user account
        - flag_copyright: Flag a post for copyright violation
        - dismiss_copyright: Dismiss a copyright claim (e.g., Fair Use applies)
        - submit: Finalize all moderation decisions and trigger grading
    """

    operation: str = Field(
        ...,
        description=(
            "Operation type: 'review_post' | 'approve_post' | 'delete_post' | "
            "'warn_user' | 'suspend_user' | 'flag_copyright' | 'dismiss_copyright' | 'submit'"
        ),
    )
    post_id: Optional[str] = Field(
        default=None,
        description="The ID of the post to act on.",
    )
    user_id: Optional[str] = Field(
        default=None,
        description="The ID of the user to act on (for suspend_user).",
    )
    reason: Optional[str] = Field(
        default=None,
        description="Justification or reasoning for the moderation decision.",
    )


def _clamp_to_open_unit(v):
    """Clamp a numeric value to strictly (0, 1) — never exactly 0.0 or 1.0."""
    if v is None:
        return v
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return max(0.001, min(0.999, float(v)))
    return v


class ModerationObservation(Observation):
    """
    Observation returned by the Content Moderation environment.

    Contains the moderation queue, policy reference, and feedback.
    All reward/score values are clamped to strictly (0, 1).
    """

    task_id: Optional[str] = Field(
        default=None,
        description="Current task identifier.",
    )
    task_description: Optional[str] = Field(
        default=None,
        description="Human-readable task instructions and ToS policy excerpt.",
    )
    moderation_queue: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="List of posts/items in the moderation queue.",
    )
    user_database: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="User account records (for cross-referencing in ban evasion tasks).",
    )
    banned_users: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        description="List of previously banned user records.",
    )
    tos_policy: Optional[str] = Field(
        default=None,
        description="Relevant Terms of Service policy text for the current task.",
    )
    current_post_detail: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Detailed view of a specific post (after review_post).",
    )
    decisions_made: Optional[int] = Field(
        default=None,
        description="Number of moderation decisions made so far.",
    )
    total_items: Optional[int] = Field(
        default=None,
        description="Total items requiring moderation.",
    )
    max_operations: Optional[int] = Field(
        default=None,
        description="Maximum allowed operations before auto-submit.",
    )
    last_action_result: Optional[str] = Field(
        default=None,
        description="Feedback message from the last action.",
    )
    last_action_error: Optional[str] = Field(
        default=None,
        description="Error message if the last action was invalid.",
    )
    score: Optional[float] = Field(
        default=None,
        description="Final score after submit — strictly in (0, 1).",
    )

    # ── Force all reward/score values into (0, 1) ──
    @field_validator("reward", mode="before")
    @classmethod
    def clamp_reward(cls, v):
        return _clamp_to_open_unit(v)

    @field_validator("score", mode="before")
    @classmethod
    def clamp_score(cls, v):
        return _clamp_to_open_unit(v)
