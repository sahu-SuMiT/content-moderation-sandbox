"""
Simulate judges' agent: reset -> make correct decisions -> submit for all 3 tasks.
Uses the gold standard from the task JSON to simulate a perfect agent.
"""
import json
import requests

BASE = "https://sumitsahu01-content-moderation-sandbox.hf.space"

# Load gold standards
with open("tasks/task_easy.json", encoding="utf-8") as f:
    easy_gold = json.load(f)["gold_standard"]
with open("tasks/task_medium.json", encoding="utf-8") as f:
    medium_gold = json.load(f)["gold_standard"]
with open("tasks/task_hard.json", encoding="utf-8") as f:
    hard_gold = json.load(f)["gold_standard"]


def run_task(task_id, gold):
    print(f"\n{'='*60}")
    print(f"  TASK: {task_id}")
    print(f"{'='*60}")

    # Reset
    r = requests.post(f"{BASE}/reset", json={"task_id": task_id}, timeout=15)
    data = r.json()
    obs = data["observation"]
    queue = obs["moderation_queue"]
    print(f"  Reset OK - {len(queue)} items, reward={data['reward']}")

    rewards = []
    step = 0

    # Make the correct decision for each item
    for item_id, gold_entry in gold.items():
        correct_action = gold_entry["action"]

        action = {"operation": correct_action, "reason": gold_entry.get("reason", "Agent decision")}
        if correct_action in ("approve_post", "delete_post", "flag_copyright", "dismiss_copyright"):
            action["post_id"] = item_id
        elif correct_action == "suspend_user":
            action["user_id"] = item_id

        r = requests.post(f"{BASE}/step", json={"action": action}, timeout=15)
        data = r.json()
        obs = data["observation"]
        step += 1
        reward = data["reward"]
        rewards.append(reward)
        err = obs.get("last_action_error")
        result = obs.get("last_action_result", "")

        marker = "OK" if not err else "ERR"
        detail = (result or "")[:60] if not err else (err or "")[:60]
        print(f"  Step {step:2d}: {correct_action:20s}({item_id}) -> reward={reward:.2f} [{marker}] {detail}")

        if data["done"]:
            score = obs.get("score")
            print(f"\n  >>> AUTO-DONE: score={score}")
            return score, rewards

    # Submit
    r = requests.post(f"{BASE}/step", json={"action": {"operation": "submit"}}, timeout=15)
    data = r.json()
    obs = data["observation"]
    score = obs.get("score")
    rewards.append(data["reward"])
    print(f"\n  >>> SUBMIT: score={score}")
    return score, rewards


# Run all 3 tasks
print("=" * 60)
print("  SIMULATING JUDGES' AGENT (perfect decisions)")
print("=" * 60)

scores = {}
scores["keyword_moderation"], _ = run_task("keyword_moderation", easy_gold)
scores["ban_evasion_detection"], _ = run_task("ban_evasion_detection", medium_gold)
scores["copyright_dispute"], _ = run_task("copyright_dispute", hard_gold)

print(f"\n{'='*60}")
print("  FINAL SCORES")
print("=" * 60)
for task, score in scores.items():
    bar = "#" * int((score or 0) * 40)
    print(f"  {task:30s} {score:.4f}  {bar}")
avg = sum(s for s in scores.values() if s) / len(scores)
print(f"\n  Average: {avg:.4f}")
print("=" * 60)
