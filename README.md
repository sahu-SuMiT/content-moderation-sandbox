---
title: Content Moderation Sandbox
emoji: 🛡️
colorFrom: red
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
tags:
  - openenv
---

# 🛡️ Trust & Safety Content Moderation Sandbox

An [OpenEnv](https://github.com/meta-pytorch/OpenEnv)-compliant reinforcement learning environment that simulates a **social media content moderator's workflow**. An AI agent must review user-generated content and enforce a complex, multi-section Terms of Service (ToS) policy — exactly as Trust & Safety teams do at companies like Meta, X, and YouTube.

## 🎯 Why Content Moderation?

Content moderation is one of the **highest-stakes human decision-making tasks** in the tech industry. Every major platform employs thousands of moderators who must:

- **Parse complex policy documents** spanning hate speech, harassment, copyright, and misinformation
- **Apply contextual judgment** — the same phrase can be innocent gaming slang or a genuine threat
- **Balance precision vs. recall** — over-moderation silences free speech; under-moderation enables harm
- **Cross-reference user data** — detecting ban evasion requires forensic analysis of IP addresses, behavioral patterns, and account metadata

This environment tests whether an LLM agent can replicate the nuanced decision-making of an experienced Trust & Safety professional, with realistic penalties that mirror real-world consequences:

| Real-World Impact | Environment Analog |
|---|---|
| Wrongly banning an innocent user → user churn, PR crisis | False positive penalty: **-2.0x** |
| Missing a policy violation → user harm, regulatory risk | False negative penalty: **-0.5x to -1.0x** |
| Correct moderation → platform integrity maintained | Correct decision: **+1.0x** |

---

## 📋 Tasks

### Task 1: Keyword Moderation (Easy ⭐)
**Objective:** Review 12 flagged posts and decide to `approve_post` or `delete_post` based on a banned keywords policy.

**What makes it interesting:** Several posts contain banned keywords in innocent contexts — a gamer saying "I'll kill you in the game," a news reporter quoting violent threats, a nurse discussing COVID "death" rates. The agent must understand **semantic context**, not just pattern-match keywords. This mirrors the #1 failure mode of rule-based moderation systems.

**Gold standard:** 12 items, mix of genuine violations (spam, harassment) and false flags (gaming, news, education).

### Task 2: Ban Evasion Detection (Medium ⭐⭐)
**Objective:** Investigate 8 flagged users suspected of being alt-accounts of previously banned users.

**What makes it interesting:** The agent receives two databases — active users and banned users — and must cross-reference:
- **IP address overlap** (same IP as a banned user?)
- **Account creation timing** (created right after a ban?)
- **Behavioral patterns** (same posting topics? mentioned by banned user's final posts?)

The agent must meet ≥2 matching criteria before suspending. False suspensions carry the heaviest penalty (-2.0x) because wrongly banning an innocent user is the most damaging error a moderator can make.

**Gold standard:** 8 users — mix of genuine evaders (3 matching criteria) and innocent users who happen to share one similarity.

### Task 3: Copyright Dispute Resolution (Hard ⭐⭐⭐)
**Objective:** Adjudicate 8 copyright disputes by analyzing content metadata, claimant evidence, and poster defenses, then apply Fair Use doctrine from the ToS.

**What makes it interesting:** This is the hardest content moderation task in practice. The agent must apply a legal framework (the 4-factor Fair Use test):
1. **Purpose** — Is it transformative (parody, commentary, education)?
2. **Nature** — Is the original creative or factual?
3. **Amount** — How much was used?
4. **Market impact** — Does it compete with the original?

Some disputes are clear-cut infringement, others are obvious Fair Use (parody, news reporting), but several are genuinely ambiguous — testing whether the agent can reason through legal-style multi-factor analysis.

**Gold standard:** 8 disputes — ranging from obvious piracy to legitimate parody and educational critique.

---

## 🔧 Action Space

All actions use typed Pydantic models (`ModerationAction`):

| Operation | Description | Required Fields |
|-----------|-------------|----------------|
| `review_post` | View detailed post info | `post_id` |
| `approve_post` | Mark post as acceptable | `post_id`, `reason` |
| `delete_post` | Remove post for ToS violation | `post_id`, `reason` |
| `warn_user` | Issue a warning | `post_id` or `user_id`, `reason` |
| `suspend_user` | Suspend a user account | `user_id`, `reason` |
| `flag_copyright` | Remove content for copyright violation | `post_id`, `reason` |
| `dismiss_copyright` | Dismiss copyright claim (Fair Use) | `post_id`, `reason` |
| `submit` | Finalize all decisions and trigger grading | — |

## 👁️ Observation Space

Returns typed `ModerationObservation` (inherits OpenEnv `Observation`):

| Field | Type | Description |
|-------|------|-------------|
| `task_id` | string | Current task identifier |
| `task_description` | string | Full task instructions + ToS policy text |
| `moderation_queue` | list[dict] | Items awaiting moderation decisions |
| `user_database` | list[dict] | User records for cross-referencing (medium task) |
| `banned_users` | list[dict] | Previously banned user records (medium task) |
| `tos_policy` | string | Relevant Terms of Service section text |
| `decisions_made` | int | Count of decisions completed so far |
| `total_items` | int | Total items requiring moderation |
| `last_action_result` | string | Feedback from the previous action |
| `last_action_error` | string | Error message if last action was invalid |
| `score` | float | Final score after submit (0.0–1.0) |

---

## 📊 Reward Function

The reward function is designed around a key insight from real-world moderation: **false positives are more damaging than false negatives**. Removing legitimate content erodes user trust far more than a delayed response to a violation.

### Final Grading (on submit)

| Task | Correct | False Positive | False Negative | Unprocessed |
|------|---------|---------------|----------------|-------------|
| Keyword Moderation | +1.0 | -1.5 (deleting innocent post) | -0.5 (approving violation) | -0.3 |
| Ban Evasion | +1.0 | -2.0 (suspending innocent user) | -0.5 (missing evader) | -0.3 |
| Copyright Dispute | +1.0 | -1.5 (removing Fair Use content) | -1.0 (ignoring infringement) | -0.3 |

### Per-Step Incremental Rewards

| Decision Quality | Reward |
|-----------------|--------|
| Correct decision | +0.05 |
| Cautious action (warn_user) | +0.02 |
| Incorrect/unknown | +0.01 |

All scores are normalized to `(0, 1)` and deterministic.

---

## 🚀 Setup & Usage

### Docker (Recommended)
```bash
docker build -t content-moderation-env:latest .
docker run --rm -p 7860:7860 content-moderation-env:latest
curl http://localhost:7860/health
```

### Without Docker
```bash
pip install -r requirements.txt
uvicorn server.app:app --host 0.0.0.0 --port 7860
```

### Running Inference
```bash
export HF_TOKEN="your_token_here"
export API_BASE_URL="https://api.openai.com/v1"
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

*Scores are approximate and may vary based on model temperature and API response quality.*

---

## 🏗️ Project Structure

```
content_moderation_sandbox/
├── openenv.yaml          # OpenEnv manifest (spec_version: 1)
├── pyproject.toml        # Project metadata & dependencies
├── requirements.txt      # Pip requirements
├── uv.lock               # Locked dependency versions
├── inference.py          # Baseline LLM inference script
├── Dockerfile            # Multi-stage container build (openenv-base)
├── models.py             # Typed Pydantic Action/Observation models
├── __init__.py           # Module exports
├── tasks/
│   ├── task_easy.json    # 12 keyword moderation posts
│   ├── task_medium.json  # 8 ban evasion users + databases
│   └── task_hard.json    # 8 copyright disputes + evidence
└── server/
    ├── __init__.py
    ├── app.py            # FastAPI via OpenEnv create_app()
    └── content_moderation_environment.py  # Core environment logic
```

---

## 🔗 Links

- **HF Space:** [sumitsahu01/content-moderation-sandbox](https://huggingface.co/spaces/sumitsahu01/content-moderation-sandbox)
- **GitHub:** [sahu-SuMiT/content-moderation-sandbox](https://github.com/sahu-SuMiT/content-moderation-sandbox)
- **OpenEnv Framework:** [meta-pytorch/OpenEnv](https://github.com/meta-pytorch/OpenEnv)

## 📝 License

Built for the Meta PyTorch OpenEnv RL Challenge Hackathon × Scaler School of Technology.
