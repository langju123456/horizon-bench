"""Signed tokens (JWT, HS256) with role, subject, org and, for the agent, whom it acts for.

A caller is (role, actor, org[, act_for]). The business system trusts nothing else: the org filters every read and
write, and an agent token with ``act_for`` may only touch that requester's records (a confused-deputy guard that
holds even if the model asks for another tenant's data).
"""

from __future__ import annotations

import time
from typing import Any

import jwt
from pydantic import BaseModel

from repair_e2e import config


class Caller(BaseModel):
    role: str
    actor: str
    org: str
    act_for: dict[str, str] | None = None  # agent only: {"role": "tenant"|"lead", "id": ..}

    def acts_for(self, role: str, rid: str) -> bool:
        """True when this caller may act for requester (role, rid): the requester themself, or an agent token
        issued for them. A legacy agent token (no act_for) is unrestricted inside its org."""
        if self.role == role:
            return self.actor == rid
        if self.role == "agent":
            return self.act_for is None or (self.act_for.get("role") == role and self.act_for.get("id") == rid)
        return False


def mint(role: str, sub: str, org: str, act_for: dict[str, str] | None = None, ttl_s: int | None = None) -> str:
    if role not in config.ROLES:
        raise ValueError(f"unknown role {role!r}")
    now = int(time.time())
    claims: dict[str, Any] = {"role": role, "sub": sub, "org": org, "iat": now,
                              "exp": now + (ttl_s or config.JWT_TTL_S)}
    if act_for:
        claims["act_for"] = act_for
    return jwt.encode(claims, config.JWT_SECRET, algorithm="HS256")


class AuthError(Exception):
    pass


def verify(token: str) -> Caller:
    """A JWT, or (when enabled) one of the fixed demo tokens of the first version, which act in the own org."""
    if config.LEGACY_TOKENS:
        if token == config.AGENT_TOKEN:
            return Caller(role="agent", actor="repair-agent", org=config.ORG)
        if token == config.MANAGER_TOKEN:
            return Caller(role="manager", actor="管家", org=config.ORG)
        if token.startswith(config.TENANT_TOKEN_PREFIX):
            return Caller(role="tenant", actor=token.removeprefix(config.TENANT_TOKEN_PREFIX), org=config.ORG)
    try:
        c = jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"], options={"require": ["exp", "role", "org"]})
    except jwt.PyJWTError as e:
        raise AuthError(f"invalid token: {type(e).__name__}") from e
    if c["role"] not in config.ROLES or c["org"] not in config.ALL_ORGS:
        raise AuthError("unknown role or org")
    return Caller(role=c["role"], actor=c.get("sub", ""), org=c["org"], act_for=c.get("act_for"))


def bearer(header: str) -> str:
    return header.removeprefix("Bearer ").strip()
