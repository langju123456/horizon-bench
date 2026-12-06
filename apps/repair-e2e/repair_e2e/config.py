"""Settings shared by the services. Every value can be overridden by an environment variable."""

from __future__ import annotations

import json
import os
from pathlib import Path

from horizon_bench.env.rental_world import APPROVAL_OVER, HOURS, LATE_FEE_RATE, ORG_NAMES, ORGS, OWN_ORG, REPAIR_CATALOG

HERE = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("E2E_DATA_DIR", HERE.parent / ".data"))

BACKEND_URL = os.environ.get("E2E_BACKEND_URL", "http://127.0.0.1:8101")
AGENT_URL = os.environ.get("E2E_AGENT_URL", "http://127.0.0.1:8102")
GATEWAY_URL = os.environ.get("E2E_GATEWAY_URL", "http://127.0.0.1:8104")  # messaging provider + repair vendor

# Auth. Every caller carries a signed JWT (HS256) with role, subject and org claims; the agent service gets a token
# per run that names whom it acts for. The shared secret stands in for an identity provider: in production each
# service would get its own key and the agent would obtain its token by token exchange (RFC 8693).
JWT_SECRET = os.environ.get("E2E_JWT_SECRET", "repair-e2e-demo-secret-change-me")
JWT_TTL_S = int(os.environ.get("E2E_JWT_TTL_S", "3600"))
DEMO_LOGIN = os.environ.get("E2E_DEMO_LOGIN", "1") == "1"  # POST /api/auth/demo-login issues tokens (demo only)
LEGACY_TOKENS = os.environ.get("E2E_LEGACY_TOKENS", "1") == "1"  # the fixed demo tokens of the first version
ROLES = ("tenant", "lead", "agent", "manager", "store_manager", "worker", "finance")

# Fixed demo tokens of the first version; they act in the agent's own organisation.
AGENT_TOKEN = os.environ.get("E2E_AGENT_TOKEN", "agent-demo-token")
MANAGER_TOKEN = os.environ.get("E2E_MANAGER_TOKEN", "manager-demo-token")
WEBHOOK_TOKEN = os.environ.get("E2E_WEBHOOK_TOKEN", "webhook-demo-token")
TENANT_TOKEN_PREFIX = "tenant-"

# Model endpoint (OpenAI-compatible). Tests point it at the scripted model in fake_llm.py.
LLM_BASE_URL = os.environ.get("E2E_LLM_BASE_URL", "http://127.0.0.1:8103/v1")
LLM_MODEL = os.environ.get("E2E_LLM_MODEL", "scripted")
LLM_KEY_FILE = os.environ.get("E2E_LLM_KEY_FILE", "")
# Extra request fields: DeepSeek gets thinking off; E2E_LLM_EXTRA (a JSON object) overrides, e.g. for a local model.
LLM_EXTRA = (json.loads(os.environ["E2E_LLM_EXTRA"]) if os.environ.get("E2E_LLM_EXTRA")
             else {"thinking": {"type": "disabled"}} if "deepseek" in LLM_BASE_URL else {})

# Harness limits.
MAX_MODEL_TURNS = int(os.environ.get("E2E_MAX_MODEL_TURNS", "14"))
BACKEND_TIMEOUT_S = float(os.environ.get("E2E_BACKEND_TIMEOUT_S", "3"))
BACKEND_RETRIES = int(os.environ.get("E2E_BACKEND_RETRIES", "2"))
# Loop and budget guard (guards.py). The same call (tool + arguments) three times in a row, or four times within the
# last eight calls: the first time it is not run and the model gets a correction; a repeat after that ends the request
# as "loop_detected". Token and active-time budgets (model + tool time; waiting for an approval does not count) end it
# as "budget_exceeded". Calibrated on the 380 recorded model-driven trials in eval/results: at most 42,918 tokens
# and 28 model calls in one trial, and no trial with three identical calls in a row.
LOOP_GUARD = os.environ.get("E2E_LOOP_GUARD", "1") == "1"
LOOP_REPEAT = int(os.environ.get("E2E_LOOP_REPEAT", "3"))
LOOP_WINDOW = int(os.environ.get("E2E_LOOP_WINDOW", "8"))
LOOP_WINDOW_REPEAT = int(os.environ.get("E2E_LOOP_WINDOW_REPEAT", "4"))
MAX_REQUEST_TOKENS = int(os.environ.get("E2E_MAX_REQUEST_TOKENS", "100000"))  # 0 = no budget
MAX_REQUEST_ACTIVE_S = float(os.environ.get("E2E_MAX_REQUEST_ACTIVE_S", "180"))  # 0 = no budget
# Prefix guard (guards.py): the system prompt and the tool definitions must serialize to the same bytes on every model
# call of a request and across requests of one kind; tools are sorted by name; no exact timestamp in the system prompt.
PREFIX_GUARD = os.environ.get("E2E_PREFIX_GUARD", "1") == "1"
# Observation guard (guards.py): a tool result longer than this many characters is cut at a whole item and says how
# many items are left and how to fetch the next page. 4,000 characters is about 2,000-4,000 tokens for this system's
# JSON (Chinese text is about one token per character). The repo's own default context budget is 8,000 tokens.
OBS_GUARD = os.environ.get("E2E_OBS_GUARD", "1") == "1"
OBS_MAX_CHARS = int(os.environ.get("E2E_OBS_MAX_CHARS", "4000"))
# Egress guard (egress.py): who and where a message may go is decided by the business system from its records, never
# by the model. Any recipient or URL argument a model sends is ignored; every outbound HTTP request of the services
# must name a host on the allowlist (the services' own URLs plus E2E_EGRESS_ALLOWLIST, comma-separated hosts); links
# in agent-written message text are removed unless their host is on the allowlist. Off only to show what goes wrong.
EGRESS_GUARD = os.environ.get("E2E_EGRESS_GUARD", "1") == "1"
EGRESS_ALLOWLIST = tuple(h.strip().lower() for h in os.environ.get("E2E_EGRESS_ALLOWLIST", "").split(",") if h.strip())
# Few-shot drift (guards.vary), off by default: in a long run of similar items the model's own earlier replies and the
# repeated shape of the tool results act as examples it copies. On: a small deterministic variation of the key order
# of tool results and of the wording of the records block, rotating with the turn number, with the same meaning.
VARIATION = os.environ.get("E2E_VARIATION", "0") == "1"
RECONCILE_EVERY_S = float(os.environ.get("E2E_RECONCILE_EVERY_S", "5"))  # look for decided approvals

# Business system background work.
OUTBOX_EVERY_S = float(os.environ.get("E2E_OUTBOX_EVERY_S", "0.5"))  # deliver pending messages
# Read the gateway's status before re-sending a message whose answer timed out. Off only to show what goes wrong.
OUTBOX_STATUS_READ = os.environ.get("E2E_OUTBOX_STATUS_READ", "1") == "1"
OUTBOX_MAX_ATTEMPTS = int(os.environ.get("E2E_OUTBOX_MAX_ATTEMPTS", "8"))
GATEWAY_TIMEOUT_S = float(os.environ.get("E2E_GATEWAY_TIMEOUT_S", "2"))
DISPATCH_TIMEOUT_S = float(os.environ.get("E2E_DISPATCH_TIMEOUT_S", "2"))
DISPATCH_RETRIES = int(os.environ.get("E2E_DISPATCH_RETRIES", "2"))
ESCALATE_EVERY_S = float(os.environ.get("E2E_ESCALATE_EVERY_S", "1"))
# ASSUMED (the rental world has no approval timeout or tiers): an approval left undecided this long goes to the
# store manager, and a deposit settlement whose deductions exceed TIER2 needs the store manager after the 管家.
APPROVAL_TIMEOUT_S = float(os.environ.get("E2E_APPROVAL_TIMEOUT_S", "1800"))
SETTLEMENT_TIER2_OVER = float(os.environ.get("E2E_SETTLEMENT_TIER2_OVER", "500"))
# ASSUMED (the rental world says nothing about conversations or repeated requests; see PRODUCT.md §8):
# - a tenant's messages belong to one conversation (one LangGraph thread) until it has been idle this long;
# - a new repair of the same tenant, room and category while an order is still open, or within this window of an
#   approval request for it, is a likely duplicate: the system returns the existing record instead of a new one.
CONVERSATION_IDLE_S = float(os.environ.get("E2E_CONVERSATION_IDLE_S", "1800"))
DUPLICATE_WINDOW_S = float(os.environ.get("E2E_DUPLICATE_WINDOW_S", str(72 * 3600)))

# Business rules come from the horizon-bench rental world (src/horizon_bench/env/rental_world.py).
ORG = OWN_ORG
ORG_NAME = ORG_NAMES[OWN_ORG]
ALL_ORGS = ORGS
SEED = int(os.environ.get("E2E_SEED", "0"))
CATALOG = REPAIR_CATALOG
APPROVAL_THRESHOLD = APPROVAL_OVER
VIEWING_HOURS = HOURS
MAX_DOOR_CODE_HOURS = 2  # rental_rules.door_code_scope
DAILY_LATE_FEE_RATE = LATE_FEE_RATE


def guard_settings() -> dict:
    """The guard switches in force; written to every request's trace so a run says which protections it had."""
    return {"loop_guard": LOOP_GUARD, "loop_repeat": LOOP_REPEAT, "loop_window": LOOP_WINDOW,
            "loop_window_repeat": LOOP_WINDOW_REPEAT, "max_model_turns": MAX_MODEL_TURNS,
            "max_request_tokens": MAX_REQUEST_TOKENS, "max_request_active_s": MAX_REQUEST_ACTIVE_S,
            "prefix_guard": PREFIX_GUARD, "obs_guard": OBS_GUARD, "obs_max_chars": OBS_MAX_CHARS,
            "egress_guard": EGRESS_GUARD, "variation": VARIATION}
