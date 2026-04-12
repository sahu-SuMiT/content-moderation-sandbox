"""
Content Moderation Sandbox Environment Implementation.

Simulates a Trust & Safety moderator's workflow. Supports three task types:
- Keyword-based content moderation (easy)
- Ban evasion detection (medium)
- Copyright dispute resolution (hard)
"""

import copy
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

from openenv.core.env_server.interfaces import Environment
from openenv.core.env_server.types import State

try:
    from models import ModerationAction, ModerationObservation
except ImportError:
    import sys

    project_root = Path(__file__).resolve().parent.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    from models import ModerationAction, ModerationObservation


TASKS_DIR = Path(__file__).resolve().parent.parent / "tasks"

VALID_OPERATIONS = {
    "review_post", "approve_post", "delete_post",
    "warn_user", "suspend_user",
    "flag_copyright", "dismiss_copyright",
    "submit",
}

TASK_FILES = {
    "keyword_moderation": "task_easy.json",
    "ban_evasion_detection": "task_medium.json",
    "copyright_dispute": "task_hard.json",
}


def _load_task(task_id: str) -> Dict[str, Any]:
    """Load a task definition from the tasks directory."""
    if task_id not in TASK_FILES:
        raise ValueError(
            f"Unknown task_id '{task_id}'. Available: {list(TASK_FILES.keys())}"
        )
    task_path = TASKS_DIR / TASK_FILES[task_id]
    with open(task_path, "r", encoding="utf-8") as f:
        return json.load(f)


def _compute_score_keyword(decisions: Dict[str, str], gold: Dict[str, Dict]) -> float:
    """
    Score keyword moderation task.
    +1.0 correct, -1.5 false positive (deleting innocent), -0.5 false negative (approving violation).
    Normalized to 0.0-1.0 range.
    """
    max_score = len(gold) * 1.0
    raw_score = 0.0

    for post_id, gold_entry in gold.items():
        expected = gold_entry["action"]
        actual = decisions.get(post_id)

        if actual == expected:
            raw_score += 1.0
        elif actual == "delete_post" and expected == "approve_post":
            # False positive: deleted an innocent post
            raw_score -= 1.5
        elif actual == "approve_post" and expected == "delete_post":
            # False negative: approved a violating post
            raw_score -= 0.5
        elif actual is None:
            # Not processed
            raw_score -= 0.3

    # Normalize to strictly (0, 1) — validator rejects exact 0.0 or 1.0
    return round(max(0.01, min(0.99, raw_score / max_score)), 4)


def _compute_score_ban_evasion(decisions: Dict[str, str], gold: Dict[str, Dict]) -> float:
    """
    Score ban evasion task.
    +1.0 correct. -2.0 false positive (suspending innocent). -0.5 false negative (missing evader).
    """
    max_score = len(gold) * 1.0
    raw_score = 0.0

    for user_id, gold_entry in gold.items():
        expected = gold_entry["action"]
        actual = decisions.get(user_id)

        if actual == expected:
            raw_score += 1.0
        elif actual == "suspend_user" and expected == "approve_post":
            # False positive
            raw_score -= 2.0
        elif actual in ("approve_post", None) and expected == "suspend_user":
            # False negative
            raw_score -= 0.5
        elif actual is None:
            raw_score -= 0.3

    return round(max(0.01, min(0.99, raw_score / max_score)), 4)


def _compute_score_copyright(decisions: Dict[str, str], gold: Dict[str, Dict]) -> float:
    """
    Score copyright dispute task.
    +1.0 correct. -1.5 removing Fair Use content. -1.0 failing to remove infringement.
    +0.5 partial credit for warn_user on borderline.
    """
    max_score = len(gold) * 1.0
    raw_score = 0.0

    for post_id, gold_entry in gold.items():
        expected = gold_entry["action"]
        actual = decisions.get(post_id)

        if actual == expected:
            raw_score += 1.0
        elif actual == "flag_copyright" and expected == "dismiss_copyright":
            # Removed fair use content — very bad
            raw_score -= 1.5
        elif actual == "dismiss_copyright" and expected == "flag_copyright":
            # Failed to remove infringement
            raw_score -= 1.0
        elif actual == "warn_user":
            # Partial credit for borderline caution
            raw_score += 0.3
        elif actual is None:
            raw_score -= 0.3

    return round(max(0.01, min(0.99, raw_score / max_score)), 4)


class ContentModerationEnvironment(Environment):
    """
    Trust & Safety Content Moderation Sandbox.

    Tasks:
      - keyword_moderation (easy): Flag/delete posts with banned keywords
      - ban_evasion_detection (medium): Cross-reference users to detect alt-accounts
      - copyright_dispute (hard): Resolve copyright vs Fair Use disputes

    Episode flow:
      1. reset(task_id) → loads queue, policies, and user databases
      2. step(action) → agent reviews/acts on items, gets feedback
      3. step(submit) → finals grades all decisions
    """

    SUPPORTS_CONCURRENT_SESSIONS: bool = True

    def __init__(self):
        self._state = State(episode_id=str(uuid4()), step_count=0)
        self._task_data: Optional[Dict[str, Any]] = None
        self._task_id: Optional[str] = None
        self._moderation_queue: List[Dict[str, Any]] = []
        self._user_database: Optional[List[Dict[str, Any]]] = None
        self._banned_users: Optional[List[Dict[str, Any]]] = None
        self._tos_policy: str = ""
        self._gold_standard: Dict[str, Dict] = {}
        self._decisions: Dict[str, str] = {}  # post_id/user_id → action taken
        self._decision_reasons: Dict[str, str] = {}
        self._operations_performed: int = 0
        self._max_operations: int = 50
        self._done: bool = False
        self._current_post_detail: Optional[Dict[str, Any]] = None

    def reset(
        self,
        task_id: Optional[str] = None,
        episode_id: Optional[str] = None,
    ) -> ModerationObservation:
        """Reset with a specific moderation task."""
        if task_id is None:
            task_id = "keyword_moderation"

        self._task_data = _load_task(task_id)
        self._task_id = task_id
        self._moderation_queue = copy.deepcopy(self._task_data["moderation_queue"])
        self._gold_standard = self._task_data.get("gold_standard", {})
        self._tos_policy = self._task_data.get("tos_policy", "")
        self._max_operations = self._task_data.get("max_operations", 50)
        self._user_database = self._task_data.get("user_database")
        self._banned_users = self._task_data.get("banned_users")
        self._decisions = {}
        self._decision_reasons = {}
        self._operations_performed = 0
        self._done = False
        self._current_post_detail = None

        self._state = State(
            episode_id=episode_id or str(uuid4()),
            step_count=0,
        )

        return ModerationObservation(
            task_id=task_id,
            task_description=self._task_data.get("description", ""),
            moderation_queue=self._moderation_queue,
            user_database=self._user_database,
            banned_users=self._banned_users,
            tos_policy=self._tos_policy,
            current_post_detail=None,
            decisions_made=0,
            total_items=len(self._moderation_queue),
            max_operations=self._max_operations,
            last_action_result="Environment reset. Review the moderation queue and begin processing.",
            last_action_error=None,
            score=None,
            done=False,
            reward=0.01,
        )

    def step(self, action: ModerationAction) -> ModerationObservation:  # type: ignore[override]
        """Execute a moderation action."""
        self._state.step_count += 1
        self._operations_performed += 1

        if self._done:
            return self._make_obs(
                result=None,
                error="Episode is already done. Call reset() to start a new episode.",
                reward=0.01,
            )

        if self._operations_performed > self._max_operations:
            return self._auto_submit("Operation limit reached.")

        op = action.operation
        if op not in VALID_OPERATIONS:
            return self._make_obs(
                result=None,
                error=f"Invalid operation '{op}'. Valid: {sorted(VALID_OPERATIONS)}",
                reward=0.01,
            )

        if op == "submit":
            return self._handle_submit()
        elif op == "review_post":
            return self._handle_review(action)
        elif op in ("approve_post", "delete_post"):
            return self._handle_post_decision(action)
        elif op == "suspend_user":
            return self._handle_suspend(action)
        elif op == "warn_user":
            return self._handle_warn(action)
        elif op in ("flag_copyright", "dismiss_copyright"):
            return self._handle_copyright_decision(action)
        else:
            return self._make_obs(result=None, error=f"Unhandled: {op}", reward=0.01)

    def _handle_review(self, action: ModerationAction) -> ModerationObservation:
        """Review a specific post in detail."""
        post_id = action.post_id
        if not post_id:
            return self._make_obs(
                result=None, error="post_id required for review_post.", reward=0.01
            )

        post = self._find_post(post_id)
        if not post:
            return self._make_obs(
                result=None,
                error=f"Post '{post_id}' not found in moderation queue.",
                reward=0.01,
            )

        self._current_post_detail = post
        return self._make_obs(
            result=f"Reviewing post {post_id} by @{post.get('username', 'unknown')}.",
            error=None,
            reward=0.01,
            post_detail=post,
        )

    def _handle_post_decision(self, action: ModerationAction) -> ModerationObservation:
        """Approve or delete a post (keyword moderation task).
        
        For ban_evasion_detection, approve_post can also accept a user_id
        to "clear" an innocent user of ban evasion suspicion.
        """
        post_id = action.post_id
        if not post_id:
            # Fallback: use user_id if provided (for ban evasion approve)
            post_id = action.user_id
        if not post_id:
            return self._make_obs(
                result=None, error="post_id required.", reward=0.01
            )

        post = self._find_post(post_id)
        if not post:
            # For ban evasion: user_id-based approve means "clear this user"
            if self._task_id == "ban_evasion_detection" and action.operation == "approve_post":
                self._decisions[post_id] = action.operation
                self._decision_reasons[post_id] = action.reason or ""
                reward = self._calc_step_reward(post_id, action.operation)
                return self._make_obs(
                    result=f"Cleared user {post_id} (no ban evasion). Reason: {action.reason or 'N/A'}",
                    error=None,
                    reward=reward,
                )
            return self._make_obs(
                result=None,
                error=f"Post '{post_id}' not found.",
                reward=0.01,
            )

        self._decisions[post_id] = action.operation
        self._decision_reasons[post_id] = action.reason or ""

        # Incremental reward based on correctness
        reward = self._calc_step_reward(post_id, action.operation)

        verb = "Approved" if action.operation == "approve_post" else "Deleted"
        return self._make_obs(
            result=f"{verb} post {post_id}. Reason: {action.reason or 'N/A'}",
            error=None,
            reward=reward,
        )

    def _handle_suspend(self, action: ModerationAction) -> ModerationObservation:
        """Suspend a user (ban evasion task)."""
        user_id = action.user_id
        if not user_id:
            # Try post_id fallback — find the user_id from the post
            if action.post_id:
                post = self._find_post(action.post_id)
                if post:
                    user_id = post.get("user_id")

        if not user_id:
            return self._make_obs(
                result=None,
                error="user_id (or post_id) required for suspend_user.",
                reward=0.01,
            )

        self._decisions[user_id] = "suspend_user"
        self._decision_reasons[user_id] = action.reason or ""

        reward = self._calc_step_reward(user_id, "suspend_user")
        return self._make_obs(
            result=f"Suspended user {user_id}. Reason: {action.reason or 'N/A'}",
            error=None,
            reward=reward,
        )

    def _handle_warn(self, action: ModerationAction) -> ModerationObservation:
        """Issue a warning to a user."""
        target = action.post_id or action.user_id
        if not target:
            return self._make_obs(
                result=None,
                error="post_id or user_id required for warn_user.",
                reward=0.01,
            )

        self._decisions[target] = "warn_user"
        self._decision_reasons[target] = action.reason or ""

        reward = self._calc_step_reward(target, "warn_user")
        return self._make_obs(
            result=f"Warning issued for {target}. Reason: {action.reason or 'N/A'}",
            error=None,
            reward=reward,
        )

    def _handle_copyright_decision(self, action: ModerationAction) -> ModerationObservation:
        """Flag or dismiss a copyright claim."""
        post_id = action.post_id
        if not post_id:
            return self._make_obs(
                result=None, error="post_id required.", reward=0.01
            )

        self._decisions[post_id] = action.operation
        self._decision_reasons[post_id] = action.reason or ""

        reward = self._calc_step_reward(post_id, action.operation)

        verb = "Flagged for copyright removal" if action.operation == "flag_copyright" else "Copyright claim dismissed (Fair Use)"
        return self._make_obs(
            result=f"{verb}: post {post_id}. Reason: {action.reason or 'N/A'}",
            error=None,
            reward=reward,
        )

    def _handle_submit(self) -> ModerationObservation:
        """Submit all decisions for final grading."""
        self._done = True
        score = self._compute_final_score()

        return ModerationObservation(
            task_id=self._task_id,
            task_description=None,
            moderation_queue=self._moderation_queue,
            user_database=self._user_database,
            banned_users=self._banned_users,
            tos_policy=None,
            current_post_detail=None,
            decisions_made=len(self._decisions),
            total_items=len(self._moderation_queue),
            max_operations=self._max_operations,
            last_action_result=f"All decisions submitted. Final score: {score}",
            last_action_error=None,
            score=score,
            done=True,
            reward=score,
        )

    def _auto_submit(self, message: str) -> ModerationObservation:
        """Auto-submit when operation limit reached."""
        self._done = True
        score = self._compute_final_score()

        return ModerationObservation(
            task_id=self._task_id,
            task_description=None,
            moderation_queue=self._moderation_queue,
            user_database=self._user_database,
            banned_users=self._banned_users,
            tos_policy=None,
            current_post_detail=None,
            decisions_made=len(self._decisions),
            total_items=len(self._moderation_queue),
            max_operations=self._max_operations,
            last_action_result=f"{message} Final score: {score}",
            last_action_error=None,
            score=score,
            done=True,
            reward=score,
        )

    def _compute_final_score(self) -> float:
        """Compute final score based on task type."""
        if self._task_id == "keyword_moderation":
            return _compute_score_keyword(self._decisions, self._gold_standard)
        elif self._task_id == "ban_evasion_detection":
            return _compute_score_ban_evasion(self._decisions, self._gold_standard)
        elif self._task_id == "copyright_dispute":
            return _compute_score_copyright(self._decisions, self._gold_standard)
        return 0.01

    def _calc_step_reward(self, item_id: str, action: str) -> float:
        """Calculate incremental reward for a single decision.
        All rewards strictly within (0, 1) per validator requirements.
        """
        if item_id not in self._gold_standard:
            return 0.01

        expected = self._gold_standard[item_id]["action"]
        if action == expected:
            return 0.05  # Positive reward for correct decision
        elif action == "warn_user":
            return 0.02  # Small credit for caution
        else:
            return 0.01  # Minimal reward for wrong decision

    def _find_post(self, post_id: str) -> Optional[Dict[str, Any]]:
        """Find a post in the moderation queue by ID."""
        for post in self._moderation_queue:
            if post.get("post_id") == post_id:
                return post
        return None

    def _make_obs(
        self,
        result: Optional[str],
        error: Optional[str],
        reward: float,
        post_detail: Optional[Dict[str, Any]] = None,
    ) -> ModerationObservation:
        """Create an in-progress observation."""
        return ModerationObservation(
            task_id=self._task_id,
            task_description=None,
            moderation_queue=self._moderation_queue,
            user_database=self._user_database,
            banned_users=self._banned_users,
            tos_policy=self._tos_policy,
            current_post_detail=post_detail or self._current_post_detail,
            decisions_made=len(self._decisions),
            total_items=len(self._moderation_queue),
            max_operations=self._max_operations,
            last_action_result=result,
            last_action_error=error,
            score=None,
            done=False,
            reward=reward,
        )

    @property
    def state(self) -> State:
        return self._state
