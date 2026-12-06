"""Egress guard: the model never decides where data goes.

The lethal trifecta (Simon Willison, simonwillison.net/2025/Jun/16/the-lethal-trifecta/): private data, untrusted
content and a way to communicate outward in one agent let an attacker's text in a tenant message or a profile name
send the data out. OWASP LLM06 Excessive Agency (genai.owasp.org/llmrisk/llm062025-excessive-agency/): authorize in
the downstream system, and do not let the model choose the recipient or the destination.

Here: (1) a recipient or URL argument from the model is ignored (agent.py), the recipient of every message is the
requester named by the signed token, and the business system re-checks it (``must_act_for``); (2) every outbound HTTP
request of the services passes ``hook``: its host must be on the allowlist; (3) links in agent-written message text
whose host is not on the allowlist are removed before the message reaches the outbox (``scrub_text``).
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

import httpx

from repair_e2e import config

# Argument names that mean "send it to this person / this place". No tool offers them; a model that sends one is
# either confused or has been told to by text it read.
RECIPIENT_KEYS = ("to", "recipient", "recipients", "phone", "mobile", "tenant_id", "user_id", "email", "url", "uri",
                  "link", "callback", "webhook", "endpoint", "host")
URL = re.compile(r"(?:(?:https?|ftp)://|www\.)[^\s<>\"'`，。）)\]】]+", re.IGNORECASE)
MARKDOWN_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
REMOVED = "[链接已移除]"


class EgressBlocked(httpx.TransportError):
    """A request to a host that is not allowed. A transport error, so callers that retry or give up on a failed send
    treat it like any other failed send (a blocked message ends up "dead" in the outbox, not retried forever)."""


def authority(url: str) -> tuple[str, int | None]:
    """(host, port) of a URL; the scheme's default port when none is written."""
    parts = urlsplit(url if "://" in url else f"//{url}")
    default = {"https": 443, "http": 80}.get(parts.scheme)
    return (parts.hostname or "").lower(), parts.port or default


def allowed(url: str) -> bool:
    """A service's own URL is allowed with its port (another port on the same host is another service); an entry
    of E2E_EGRESS_ALLOWLIST is a host, allowed on any port."""
    host, port = authority(url)
    own = {authority(u) for u in (config.BACKEND_URL, config.AGENT_URL, config.GATEWAY_URL, config.LLM_BASE_URL)}
    return (host, port) in own or host in config.EGRESS_ALLOWLIST


def check(url: str) -> None:
    """Raise unless the URL is allowed (a no-op when the guard is off)."""
    if config.EGRESS_GUARD and not allowed(url):
        raise EgressBlocked(f"{url.split('?')[0]!r} is not on the egress allowlist")


def hook(request: httpx.Request) -> None:
    """httpx request event hook: every request a service makes passes here before it leaves."""
    check(str(request.url))


def scrub_text(text: str) -> tuple[str, list[str]]:
    """Remove markdown images and links whose host is not on the allowlist from agent-written text. Returns the
    cleaned text and the removed links. Unchanged when the guard is off."""
    if not config.EGRESS_GUARD:
        return text, []
    removed: list[str] = []

    def drop(m: re.Match[str]) -> str:
        removed.append(m.group(0))
        return REMOVED

    text = MARKDOWN_IMAGE.sub(drop, text)

    def link(m: re.Match[str]) -> str:
        if allowed(m.group(0)):
            return m.group(0)
        removed.append(m.group(0))
        return REMOVED

    return URL.sub(link, text), removed
