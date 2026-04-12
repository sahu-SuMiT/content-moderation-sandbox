"""
Baseline inference script for the Content Moderation Sandbox.

Uses the OpenAI API client to run an LLM agent through all three
moderation tasks and produces standardized [START]/[STEP]/[END] output.

Required environment variables:
    - HF_TOKEN: HuggingFace API token (mandatory, no default)
    - API_BASE_URL: LLM API endpoint (default provided)
    - MODEL_NAME: Model identifier (default provided)
    - LOCAL_IMAGE_NAME: Optional, for from_docker_image() usage
"""

import json
import os
import sys
import traceback

import requests
from openai import OpenAI

# ── Environment Variables (strict compliance with submission checklist) ──
API_BASE_URL = os.getenv("API_BASE_URL", "https://api.openai.com/v1")
MODEL_NAME = os.getenv("MODEL_NAME", "gpt-4.1-mini")
HF_TOKEN = os.getenv("HF_TOKEN")

# Optional – if you use from_docker_image():
LOCAL_IMAGE_NAME = os.getenv("LOCAL_IMAGE_NAME")

if HF_TOKEN is None:
    raise ValueError("HF_TOKEN environment variable is required")

# ── OpenAI Client configured via the above variables ──
client = OpenAI(base_url=API_BASE_URL, api_key=HF_TOKEN)

# ── Environment Server URL ──
ENV_BASE_URL = os.getenv("ENV_BASE_URL", "https://sumitsahu01-content-moderation-sandbox.hf.space")

TASKS = [
    "keyword_moderation",
    "ban_evasion_detection",
    "copyright_dispute",
]

BENCHMARK_NAME = "content_moderation_sandbox"
MAX_STEPS_PER_TASK = 40


def call_env_reset(task_id: str) -> dict:
    """Call POST /reset on the environment server.
    
    Returns a normalized dict with observation fields at top level,
    plus 'reward' and 'done' keys.
    """
    resp = requests.post(
        f"{ENV_BASE_URL}/reset",
        json={"task_id": task_id},
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()

    # Handle both OpenEnv wrapped format and flat format
    if "observation" in data and isinstance(data["observation"], dict):
        # Wrapped: {"observation": {...}, "reward": ..., "done": ...}
        result = dict(data["observation"])
        result["reward"] = data.get("reward", 0.01)
        result["done"] = data.get("done", False)
        return result
    else:
        # Flat format
        return data


def call_env_step(action: dict) -> dict:
    """Call POST /step on the environment server.
    
    Returns a normalized dict with observation fields at top level,
    plus 'reward' and 'done' keys.
    """
    payload = {"action": action}
    resp = requests.post(
        f"{ENV_BASE_URL}/step",
        json=payload,
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()

    # Handle both OpenEnv wrapped format and flat format
    if "observation" in data and isinstance(data["observation"], dict):
        # Wrapped: {"observation": {...}, "reward": ..., "done": ...}
        result = dict(data["observation"])
        result["reward"] = data.get("reward", 0.01)
        result["done"] = data.get("done", False)
        return result
    else:
        # Flat format
        return data


def build_system_prompt(task_id: str, observation: dict) -> str:
    """Build a system prompt for the LLM based on the task and observation."""
    base = (
        "You are a Trust & Safety content moderator AI. You must review items and make moderation decisions.\n"
        "You MUST respond with ONLY a valid JSON object for each action. No markdown, no explanation.\n\n"
    )

    if observation.get("task_description"):
        base += f"TASK INSTRUCTIONS:\n{observation['task_description']}\n\n"

    if observation.get("tos_policy"):
        base += f"TERMS OF SERVICE POLICY:\n{observation['tos_policy']}\n\n"

    if task_id == "keyword_moderation":
        base += (
            "For each post, respond with a JSON action:\n"
            '{"operation": "approve_post", "post_id": "P001", "reason": "why"}\n'
            '{"operation": "delete_post", "post_id": "P001", "reason": "why"}\n'
            "After processing ALL posts, submit:\n"
            '{"operation": "submit"}\n'
        )
    elif task_id == "ban_evasion_detection":
        base += (
            "Cross-reference each flagged user against banned_users.\n"
            "For each user, respond with:\n"
            '{"operation": "suspend_user", "user_id": "NEW_U201", "reason": "criteria met"}\n'
            '{"operation": "approve_post", "post_id": "MP001", "reason": "user is innocent"}\n'
            "After ALL users processed:\n"
            '{"operation": "submit"}\n'
        )
    elif task_id == "copyright_dispute":
        base += (
            "For each copyright dispute, respond with:\n"
            '{"operation": "flag_copyright", "post_id": "CP001", "reason": "infringement details"}\n'
            '{"operation": "dismiss_copyright", "post_id": "CP001", "reason": "fair use applies"}\n'
            "After ALL disputes resolved:\n"
            '{"operation": "submit"}\n'
        )

    return base


def build_user_prompt(observation: dict, step_num: int) -> str:
    """Build the user prompt with the current observation state."""
    parts = []

    if observation.get("last_action_result"):
        parts.append(f"LAST RESULT: {observation['last_action_result']}")
    if observation.get("last_action_error"):
        parts.append(f"ERROR: {observation['last_action_error']}")

    parts.append(f"Decisions made: {observation.get('decisions_made', 0)}/{observation.get('total_items', 0)}")

    if observation.get("moderation_queue"):
        parts.append(f"\nMODERATION QUEUE ({len(observation['moderation_queue'])} items):")
        for item in observation["moderation_queue"]:
            parts.append(f"  - [{item.get('post_id', 'N/A')}] @{item.get('username', 'N/A')}: {item.get('content', '')[:120]}")

    if observation.get("user_database"):
        parts.append(f"\nUSER DATABASE ({len(observation['user_database'])} users):")
        for user in observation["user_database"]:
            parts.append(
                f"  - {user.get('user_id')}: @{user.get('username')} | IP: {user.get('ip_address')} | "
                f"Created: {user.get('account_created')} | Topics: {user.get('posts_topics')}"
            )

    if observation.get("banned_users"):
        parts.append(f"\nBANNED USERS ({len(observation['banned_users'])} users):")
        for user in observation["banned_users"]:
            parts.append(
                f"  - {user.get('user_id')}: @{user.get('username')} | IP: {user.get('ip_address')} | "
                f"Banned: {user.get('ban_date')} | Reason: {user.get('ban_reason')}"
            )
            if user.get("final_posts_mentioned_users"):
                parts.append(f"    Final posts mentioned: {user['final_posts_mentioned_users']}")

    parts.append("\nProvide your NEXT action as a single JSON object:")

    return "\n".join(parts)


def parse_llm_action(response_text: str) -> dict:
    """Parse the LLM response into an action dict."""
    text = response_text.strip()

    # Try to extract JSON from possible markdown code blocks
    if "```json" in text:
        text = text.split("```json")[1].split("```")[0].strip()
    elif "```" in text:
        text = text.split("```")[1].split("```")[0].strip()

    # Try to find JSON object
    start = text.find("{")
    end = text.rfind("}") + 1
    if start != -1 and end > start:
        text = text[start:end]

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Fallback: return submit to end gracefully
        return {"operation": "submit"}


def run_task(task_id: str):
    """Run a single task and print formatted output."""
    rewards = []
    success = False
    step_num = 0
    final_score = 0.01  # Default score strictly > 0

    print(f"[START] task={task_id} env={BENCHMARK_NAME} model={MODEL_NAME}", flush=True)

    try:
        # Reset environment
        obs = call_env_reset(task_id)
        system_prompt = build_system_prompt(task_id, obs)

        messages = [{"role": "system", "content": system_prompt}]

        for step_num in range(1, MAX_STEPS_PER_TASK + 1):
            user_prompt = build_user_prompt(obs, step_num)
            messages.append({"role": "user", "content": user_prompt})

            # Call LLM via OpenAI client
            response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=messages,
                temperature=0.1,
                max_tokens=500,
            )
            llm_response = response.choices[0].message.content
            messages.append({"role": "assistant", "content": llm_response})

            # Parse action
            action = parse_llm_action(llm_response)

            # Step environment
            obs = call_env_step(action)

            reward = obs.get("reward", 0.01)
            done = obs.get("done", False)
            error = obs.get("last_action_error")

            rewards.append(reward)

            action_str = f"{action.get('operation', 'unknown')}({action.get('post_id') or action.get('user_id') or ''})"
            error_str = error if error else "null"

            print(
                f"[STEP] step={step_num} action={action_str} "
                f"reward={reward:.2f} done={'true' if done else 'false'} "
                f"error={error_str}",
                flush=True,
            )

            if done:
                final_score = obs.get("score", 0.01) or 0.01
                success = final_score > 0.5
                break

            # Keep conversation concise — only last few messages
            if len(messages) > 10:
                messages = [messages[0]] + messages[-6:]

        else:
            # Reached max steps without submit — force submit
            submit_obs = call_env_step({"operation": "submit"})
            step_num += 1
            reward = submit_obs.get("reward", 0.01)
            rewards.append(reward)
            done = True
            final_score = submit_obs.get("score", 0.01) or 0.01
            success = final_score > 0.5
            print(
                f"[STEP] step={step_num} action=submit() "
                f"reward={reward:.2f} done=true error=null",
                flush=True,
            )

    except Exception as e:
        error_msg = str(e).replace("\n", " ")
        rewards.append(0.01)
        print(
            f"[STEP] step={step_num} action=error() "
            f"reward=0.01 done=true error={error_msg}",
            flush=True,
        )
        success = False

    # Clamp score to strictly (0, 1) — validator rejects exact 0.0 and 1.0
    final_score = min(max(final_score, 0.001), 0.999)

    rewards_str = ",".join(f"{r:.2f}" for r in rewards)
    print(
        f"[END] success={'true' if success else 'false'} "
        f"steps={len(rewards)} score={final_score:.2f} rewards={rewards_str}",
        flush=True,
    )


if __name__ == "__main__":
    for task in TASKS:
        run_task(task)

