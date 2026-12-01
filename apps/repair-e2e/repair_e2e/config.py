"""Settings shared by the three services. Every value can be overridden by an environment variable."""

from __future__ import annotations

import os
from pathlib import Path

from horizon_bench.env.rental_world import APPROVAL_OVER, ORG_NAMES, OWN_ORG, REPAIR_CATALOG

HERE = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("E2E_DATA_DIR", HERE.parent / ".data"))

BACKEND_URL = os.environ.get("E2E_BACKEND_URL", "http://127.0.0.1:8101")
AGENT_URL = os.environ.get("E2E_AGENT_URL", "http://127.0.0.1:8102")

# Demo credentials. One bearer token per role; a tenant token names the tenant it belongs to.
AGENT_TOKEN = os.environ.get("E2E_AGENT_TOKEN", "agent-demo-token")
MANAGER_TOKEN = os.environ.get("E2E_MANAGER_TOKEN", "manager-demo-token")
WEBHOOK_TOKEN = os.environ.get("E2E_WEBHOOK_TOKEN", "webhook-demo-token")
TENANT_TOKEN_PREFIX = "tenant-"

# Model endpoint (OpenAI-compatible). Tests point it at the scripted model in fake_llm.py.
LLM_BASE_URL = os.environ.get("E2E_LLM_BASE_URL", "http://127.0.0.1:8103/v1")
LLM_MODEL = os.environ.get("E2E_LLM_MODEL", "scripted")
LLM_KEY_FILE = os.environ.get("E2E_LLM_KEY_FILE", "")
LLM_EXTRA = {"thinking": {"type": "disabled"}} if "deepseek" in LLM_BASE_URL else {}

# Harness limits.
MAX_MODEL_TURNS = int(os.environ.get("E2E_MAX_MODEL_TURNS", "12"))
BACKEND_TIMEOUT_S = float(os.environ.get("E2E_BACKEND_TIMEOUT_S", "3"))
BACKEND_RETRIES = int(os.environ.get("E2E_BACKEND_RETRIES", "2"))
RECONCILE_EVERY_S = float(os.environ.get("E2E_RECONCILE_EVERY_S", "5"))  # look for decided approvals

# Business rules come from the horizon-bench rental world (src/horizon_bench/env/rental_world.py).
ORG = OWN_ORG
ORG_NAME = ORG_NAMES[OWN_ORG]
SEED = int(os.environ.get("E2E_SEED", "0"))
CATALOG = REPAIR_CATALOG
APPROVAL_THRESHOLD = APPROVAL_OVER
