"""Debug: test reset then step in sequence."""
import requests, json

BASE = "https://sumitsahu01-content-moderation-sandbox.hf.space"
s = requests.Session()

# Reset
print("=== RESET ===")
r = s.post(f"{BASE}/reset", json={"task_id": "keyword_moderation"}, timeout=15)
reset_data = r.json()
print(f"Keys: {list(reset_data.keys())}")
obs = reset_data.get("observation", reset_data)
print(f"task_id: {obs.get('task_id')}")
print(f"total_items: {obs.get('total_items')}")

# Step  
print("\n=== STEP ===")
r = s.post(f"{BASE}/step", json={"action": {"operation": "approve_post", "post_id": "P001", "reason": "test"}}, timeout=15)
step_data = r.json()
print(f"Keys: {list(step_data.keys())}")
print(json.dumps(step_data, indent=2, default=str)[:1000])

# Check if there's a different endpoint format
print("\n=== TRY /step without action wrapper ===")
r2 = s.post(f"{BASE}/reset", json={"task_id": "keyword_moderation"}, timeout=15)
r3 = s.post(f"{BASE}/step", json={"operation": "approve_post", "post_id": "P001", "reason": "test"}, timeout=15)
print(f"Status: {r3.status_code}")
print(json.dumps(r3.json(), indent=2, default=str)[:1000])
