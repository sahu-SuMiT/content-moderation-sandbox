"""Full verification: state persistence, all 3 tasks, score range, openenv validate."""
import requests
import json

BASE = "https://sumitsahu01-content-moderation-sandbox.hf.space"
ALL_OK = True

def check(cond, msg):
    global ALL_OK
    if cond:
        print(f"  ✅ {msg}")
    else:
        print(f"  ❌ {msg}")
        ALL_OK = False

print("=" * 60)
print("FULL VERIFICATION")
print("=" * 60)

# 1. Health check
print("\n1. Health check")
r = requests.get(f"{BASE}/health", timeout=10)
check(r.status_code == 200, f"Health: {r.status_code}")

# 2. Ping /reset with empty body (validator test)
print("\n2. Ping /reset with empty body")
r = requests.post(f"{BASE}/reset", json={}, timeout=15)
check(r.status_code == 200, f"Reset with {{}}: {r.status_code}")

# 3. Each task: reset -> step -> step -> submit (full flow)
for task in ["keyword_moderation", "ban_evasion_detection", "copyright_dispute"]:
    print(f"\n3. Full flow: {task}")
    
    # Reset
    r = requests.post(f"{BASE}/reset", json={"task_id": task}, timeout=15)
    data = r.json()
    obs = data["observation"]
    check("observation" in data, "Wrapped OpenEnv format")
    check(0 < data["reward"] < 1, f"Reset reward={data['reward']} in (0,1)")
    
    total = obs.get("total_items", 0)
    queue = obs.get("moderation_queue", [])
    check(len(queue) > 0, f"Has {len(queue)} items in queue")
    
    # Step: make a real decision
    item = queue[0]
    pid = item.get("post_id") or item.get("user_id")
    
    if task == "keyword_moderation":
        action = {"operation": "approve_post", "post_id": pid, "reason": "Looks fine"}
    elif task == "ban_evasion_detection":
        action = {"operation": "suspend_user", "user_id": pid, "reason": "Ban evader"}
    else:
        action = {"operation": "flag_copyright", "post_id": pid, "reason": "Infringement"}
    
    r = requests.post(f"{BASE}/step", json={"action": action}, timeout=15)
    data = r.json()
    obs = data["observation"]
    check(obs.get("last_action_error") is None, f"No error on step (got: {obs.get('last_action_error')})")
    check(obs.get("decisions_made", 0) >= 1, f"Decisions made: {obs.get('decisions_made')}")
    check(0 < data["reward"] < 1, f"Step reward={data['reward']} in (0,1)")
    
    # Submit
    r = requests.post(f"{BASE}/step", json={"action": {"operation": "submit"}}, timeout=15)
    data = r.json()
    obs = data["observation"]
    score = obs.get("score")
    check(score is not None, f"Score exists: {score}")
    check(0 < score < 1, f"Score={score} in (0,1)")
    check(0 < data["reward"] < 1, f"Submit reward={data['reward']} in (0,1)")
    check(data["done"] == True, f"Done=True after submit")

# 4. openenv validate
print("\n4. openenv validate")
try:
    from openenv.cli._validation import validate_running_environment
    result = validate_running_environment(BASE)
    passed = result["summary"]["passed_count"]
    total_checks = result["summary"]["total_count"]
    check(result["passed"], f"openenv validate: {passed}/{total_checks} checks passed")
except Exception as e:
    print(f"  ⚠️ Could not run: {e}")

print("\n" + "=" * 60)
if ALL_OK:
    print("🎉 ALL CHECKS PASSED!")
else:
    print("⚠️ SOME CHECKS FAILED - see above")
print("=" * 60)
