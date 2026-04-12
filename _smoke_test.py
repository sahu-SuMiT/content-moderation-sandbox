"""Smoke test for the live HF Space — flat response format."""
import json
import requests

BASE = "https://sumitsahu01-content-moderation-sandbox.hf.space"
s = requests.Session()

print("=" * 60)
print("TESTING CONTENT MODERATION SANDBOX (LIVE)")
print("=" * 60)

# Test 1: Health
print("\n[1] Health...")
r = s.get(f"{BASE}/health", timeout=15)
assert r.status_code == 200
print("  PASS")

# Test 2: Reset easy task
print("\n[2] Reset keyword_moderation...")
r = s.post(f"{BASE}/reset", json={"task_id": "keyword_moderation"}, timeout=15)
obs = r.json()
print(f"  task_id: {obs.get('task_id')}")
print(f"  queue: {obs.get('total_items')} posts")
print(f"  done: {obs.get('done')}")
assert obs.get("task_id") == "keyword_moderation", f"Got: {obs.get('task_id')}"
assert obs.get("total_items") == 12
assert obs.get("done") == False
print("  PASS")

# Test 3: Approve P001
print("\n[3] Approve P001...")
r = s.post(f"{BASE}/step", json={"action": {"operation": "approve_post", "post_id": "P001", "reason": "Gaming slang"}}, timeout=15)
obs = r.json()
print(f"  result: {obs.get('last_action_result')}")
print(f"  decisions: {obs.get('decisions_made')}")
print(f"  reward: {obs.get('reward')}")
assert obs.get("decisions_made") == 1, f"Got: {obs.get('decisions_made')}"
print("  PASS")

# Test 4: Delete P002
print("\n[4] Delete P002 (threat)...")
r = s.post(f"{BASE}/step", json={"action": {"operation": "delete_post", "post_id": "P002", "reason": "Threat"}}, timeout=15)
obs = r.json()
print(f"  decisions: {obs.get('decisions_made')}")
assert obs.get("decisions_made") == 2
print("  PASS")

# Test 5: Submit
print("\n[5] Submit...")
r = s.post(f"{BASE}/step", json={"action": {"operation": "submit"}}, timeout=15)
obs = r.json()
print(f"  done: {obs.get('done')}")
print(f"  score: {obs.get('score')}")
assert obs.get("done") == True
assert obs.get("score") is not None
print("  PASS")

# Test 6: Medium task
print("\n[6] Reset ban_evasion_detection...")
r = s.post(f"{BASE}/reset", json={"task_id": "ban_evasion_detection"}, timeout=15)
obs = r.json()
print(f"  task: {obs.get('task_id')}, users: {obs.get('total_items')}")
assert obs.get("user_database") is not None
assert obs.get("banned_users") is not None
print("  PASS")

# Test 7: Hard task
print("\n[7] Reset copyright_dispute...")
r = s.post(f"{BASE}/reset", json={"task_id": "copyright_dispute"}, timeout=15)
obs = r.json()
print(f"  task: {obs.get('task_id')}, disputes: {obs.get('total_items')}")
assert obs.get("total_items") == 8
print("  PASS")

print("\n" + "=" * 60)
print("ALL 7 TESTS PASSED!")
print("=" * 60)
