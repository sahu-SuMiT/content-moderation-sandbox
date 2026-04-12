"""Verify ALL rewards and scores are strictly in (0, 1)."""
import time, requests

BASE = "https://sumitsahu01-content-moderation-sandbox.hf.space"

print("Waiting for HF rebuild...")
for i in range(30):
    try:
        r = requests.get(f"{BASE}/health", timeout=10)
        if r.status_code == 200:
            print(f"  UP after {(i+1)*10}s")
            break
    except:
        pass
    print(f"  waiting... {(i+1)*10}s")
    time.sleep(10)

time.sleep(5)

def check_range(val, name):
    """Check value is strictly in (0, 1)."""
    if val is None:
        return  # None is OK for score on non-submit steps
    assert 0 < val < 1, f"FAIL: {name}={val} is NOT in (0, 1)!"
    print(f"  OK: {name}={val}")

for task in ["keyword_moderation", "ban_evasion_detection", "copyright_dispute"]:
    print(f"\n=== {task} ===")

    # Reset
    r = requests.post(f"{BASE}/reset", json={"task_id": task}, timeout=15)
    obs = r.json()
    check_range(obs.get("reward"), "reset.reward")

    # Step (approve first item)
    first_item = obs["moderation_queue"][0]
    item_id = first_item.get("post_id") or first_item.get("user_id")
    op = "approve_post"
    if task == "ban_evasion_detection":
        op = "suspend_user"
        item_id = first_item.get("user_id")
        action = {"operation": op, "user_id": item_id, "reason": "test"}
    elif task == "copyright_dispute":
        op = "flag_copyright"
        action = {"operation": op, "post_id": item_id, "reason": "test"}
    else:
        action = {"operation": op, "post_id": item_id, "reason": "test"}

    r = requests.post(f"{BASE}/step", json={"action": action}, timeout=15)
    obs = r.json()
    check_range(obs.get("reward"), "step.reward")

    # Submit
    r = requests.post(f"{BASE}/step", json={"action": {"operation": "submit"}}, timeout=15)
    obs = r.json()
    check_range(obs.get("reward"), "submit.reward")
    check_range(obs.get("score"), "submit.score")

print("\n*** ALL VALUES STRICTLY IN (0, 1) ***")
