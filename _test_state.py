"""Test if state persists between reset and step calls."""
import requests

BASE = "https://sumitsahu01-content-moderation-sandbox.hf.space"

# Reset
r = requests.post(f"{BASE}/reset", json={"task_id": "keyword_moderation"}, timeout=15)
data = r.json()
obs = data["observation"]
ids = [p["post_id"] for p in obs["moderation_queue"]]
print(f"Reset returned {len(ids)} posts: {ids}")

# Now try to approve P001
r = requests.post(f"{BASE}/step", json={"action": {"operation": "approve_post", "post_id": "P001", "reason": "test"}}, timeout=15)
data = r.json()
obs = data["observation"]
err = obs.get("last_action_error")
result = obs.get("last_action_result")
decisions = obs.get("decisions_made")
print(f"Error: {err}")
print(f"Result: {result}")
print(f"Decisions: {decisions}")
print(f"Reward: {data['reward']}")
