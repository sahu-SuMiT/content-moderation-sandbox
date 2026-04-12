"""Verify OpenEnv-format responses with all scores/rewards in (0, 1)."""
import time, requests, json

BASE = "https://sumitsahu01-content-moderation-sandbox.hf.space"

print("Waiting for HF Space rebuild (5 min)...")
for i in range(36):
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

def check(val, name, allow_none=False):
    if val is None and allow_none:
        return
    if val is None:
        print(f"  WARN: {name} is None")
        return
    if isinstance(val, bool):
        return  # booleans are OK
    assert 0 < val < 1, f"FAIL: {name}={val} NOT in (0,1)!"
    print(f"  OK: {name}={val}")

for task in ["keyword_moderation", "ban_evasion_detection", "copyright_dispute"]:
    print(f"\n=== {task} ===")
    
    # Test reset
    r = requests.post(f"{BASE}/reset", json={"task_id": task}, timeout=15)
    data = r.json()
    print(f"  Response keys: {list(data.keys())}")
    
    # Check if wrapped format
    if "observation" in data:
        print("  Format: WRAPPED (OpenEnv standard)")
        obs = data["observation"]
        check(data.get("reward"), "reset.reward")
    else:
        print("  Format: FLAT")
        obs = data
        check(data.get("reward"), "reset.reward")
    
    # Step: submit immediately to test final score
    r = requests.post(f"{BASE}/step", json={"action": {"operation": "submit"}}, timeout=15)
    data = r.json()
    
    if "observation" in data:
        obs = data["observation"]
        check(data.get("reward"), "submit.reward")
        check(obs.get("score"), "submit.obs.score", allow_none=True)
    else:
        check(data.get("reward"), "submit.reward")
        check(data.get("score"), "submit.score", allow_none=True)
    
    done = data.get("done", False)
    print(f"  done={done}")

print("\n*** VERIFICATION COMPLETE ***")
