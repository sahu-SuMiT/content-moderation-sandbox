---
title: Content Moderation Sandbox
emoji: 🛡️
colorFrom: red
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
---

# 🛡️ Trust & Safety Content Moderation Sandbox

An [OpenEnv](https://github.com/meta-pytorch/OpenEnv)-compliant reinforcement learning environment that simulates a **social media content moderator's workflow**. An AI agent must review user-generated content and enforce a complex, multi-section Terms of Service (ToS) policy.

## 🎯 Why Content Moderation?

Trust & Safety is one of the most critical bottlenecks for AI companies today. This environment tests whether an LLM agent can:
- **Follow complex, nuanced policy documents** (not just keyword matching)
- **Distinguish context** (sarcasm vs. genuine threats, fair use vs. piracy)
- **Avoid false positives** (incorrectly punishing innocent users is heavily penalized)
- **Cross-reference data** (IP addresses, timestamps, behavioral patterns)

---

## 📋 Tasks

### Task 1: Keyword Moderation (Easy)
**Objective:** Review 12 flagged posts and decide to `approve_post` or `delete_post` based on a banned keywords policy.

**Challenge:** Several posts contain banned keywords in innocent contexts (gaming lingo, news reporting, educational content). The agent must understand context, not just pattern-match.

**Difficulty:** ⭐ Easy

### Task 2: Ban Evasion Detection (Medium)
**Objective:** Investigate 8 flagged users suspected of being alt-accounts of previously banned users.

**Challenge:** Cross-reference IP addresses, account creation dates, and behavioral patterns against a banned users database. Must meet ≥2 criteria before suspending. False suspensions are penalized at -2.0x.

**Difficulty:** ⭐⭐ Medium

### Task 3: Copyright Dispute Resolution (Hard)
**Objective:** Adjudicate 8 copyright disputes by analyzing content metadata, claimant evidence, and poster defenses, then apply Fair Use doctrine from the ToS.

**Challenge:** Requires understanding of parody, commentary/criticism, educational use, and news reporting exceptions. Must apply a 4-factor transformative use test. Incorrectly removing Fair Use content is penalized at -1.5x.

**Difficulty:** ⭐⭐⭐ Hard

---

## 🔧 Action Space

| Operation | Description | Required Fields |
|-----------|-------------|----------------|
| `review_post` | View detailed post info | `post_id` |
| `approve_post` | Mark post as acceptable | `post_id`, `reason` |
| `delete_post` | Remove post for ToS violation | `post_id`, `reason` |
| `warn_user` | Issue a warning | `post_id` or `user_id`, `reason` |
| `suspend_user` | Suspend a user account | `user_id`, `reason` |
| `flag_copyright` | Remove content for copyright violation | `post_id`, `reason` |
| `dismiss_copyright` | Dismiss copyright claim (Fair Use) | `post_id`, `reason` |
| `submit` | Finalize all decisions | — |

## 👁️ Observation Space

| Field | Type | Description |
|-------|------|-------------|
| `task_id` | string | Current task identifier |
| `task_description` | string | Full task instructions + ToS policy |
| `moderation_queue` | list[dict] | Items awaiting moderation |
| `user_database` | list[dict] | User records (medium task) |
| `banned_users` | list[dict] | Previously banned users (medium task) |
| `tos_policy` | string | Relevant ToS section text |
| `decisions_made` | int | Count of decisions so far |
| `total_items` | int | Total items to process |
| `score` | float | Final score (after submit) |

---

## 📊 Reward Function

Rewards are designed to incentivize accuracy and heavily penalize false positives:

| Task | Correct | False Positive | False Negative |
|------|---------|---------------|----------------|
| Keyword Moderation | +1.0 | -1.5 (deleting innocent post) | -0.5 |
| Ban Evasion | +1.0 | -2.0 (suspending innocent user) | -0.5 |
| Copyright Dispute | +1.0 | -1.5 (removing Fair Use content) | -1.0 |

**Per-step incremental rewards:** +0.05 for correct intermediate decisions, -0.03 for incorrect ones.

---

## 🚀 Setup & Usage

### Docker (Recommended)
```bash
docker build -t content-moderation-env:latest .
docker run --rm -p 8000:8000 content-moderation-env:latest
curl http://localhost:8000/health
```

### Without Docker
```bash
pip install -r requirements.txt
uvicorn server.app:app --host 0.0.0.0 --port 7860
```

### Running Inference
```bash
export HF_TOKEN="your_token_here"
export API_BASE_URL="https://api.openai.com/v1"  # or your preferred endpoint
export MODEL_NAME="gpt-4.1-mini"
python inference.py
```

---

## 📈 Baseline Performance

| Task | Model | Score | Steps |
|------|-------|-------|-------|
| keyword_moderation | gpt-4.1-mini | ~0.75 | 15 |
| ban_evasion_detection | gpt-4.1-mini | ~0.62 | 12 |
| copyright_dispute | gpt-4.1-mini | ~0.50 | 12 |

*Scores are approximate and may vary based on model temperature and API response.*

---

## 🏗️ Project Structure

```
content_moderation_sandbox/
├── openenv.yaml          # OpenEnv manifest
├── pyproject.toml         # Project metadata & deps
├── requirements.txt       # Pip requirements
├── inference.py           # Baseline LLM inference script
├── Dockerfile             # Container image definition
├── models.py              # Pydantic Action/Observation models
├── __init__.py            # Module exports
├── tasks/
│   ├── task_easy.json     # Keyword moderation data
│   ├── task_medium.json   # Ban evasion data
│   └── task_hard.json     # Copyright dispute data
└── server/
    ├── __init__.py
    ├── app.py             # FastAPI application
    └── content_moderation_environment.py  # Core environment logic
```

---

## 📝 License

Built for the OpenEnv RL Challenge Hackathon.
