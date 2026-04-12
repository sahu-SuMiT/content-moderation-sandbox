"""Quick end-to-end live test of the environment."""
import requests

BASE = "https://sumitsahu01-content-moderation-sandbox.hf.space"

for task in ["keyword_moderation", "ban_evasion_detection", "copyright_dispute"]:
    print(f"=== {task} ===")
    
    # Reset
    r = requests.post(f"{BASE}/reset", json={"task_id": task}, timeout=15)
    data = r.json()
    obs = data["observation"]
    total = obs.get("total_items", "?")
    print(f"  Reset OK - {total} items, reward={data['reward']}")
    
    # Make one decision
    queue = obs.get("moderation_queue", [])
    if queue:
        item = queue[0]
        pid = item.get("post_id") or item.get("user_id")
        if task == "ban_evasion_detection":
            action = {"operation": "suspend_user", "user_id": pid, "reason": "test"}
        elif task == "copyright_dispute":
            action = {"operation": "flag_copyright", "post_id": pid, "reason": "test"}
        else:
            action = {"operation": "approve_post", "post_id": pid, "reason": "test"}
        
        r = requests.post(f"{BASE}/step", json={"action": action}, timeout=15)
        data = r.json()
        print(f"  Step OK - reward={data['reward']}, done={data['done']}")
    
    # Submit
    r = requests.post(f"{BASE}/step", json={"action": {"operation": "submit"}}, timeout=15)
    data = r.json()
    obs = data["observation"]
    print(f"  Submit OK - score={obs.get('score')}, reward={data['reward']}, done={data['done']}")
    print()

print("ALL 3 TASKS WORK!")
