"""Optional Claude (Anthropic) language-model provider with graceful fallback.

Every caller treats a ``None`` return as "use the local rule-based engine",
so the platform is fully functional without network access or credentials.

Configuration (environment variables)
-------------------------------------
SYNTH_LLM_MODE   ``auto`` (default): use Claude when the ``anthropic`` package
                 and credentials are available; ``off``: never call the API.
SYNTH_LLM_MODEL  Model id, default ``claude-opus-5-5``.
Credentials      Resolved by the SDK: ``ANTHROPIC_API_KEY`` or an
                 ``ant auth login`` profile.

A circuit breaker disables the provider for a few minutes after an
authentication, connection or rate-limit failure, so the UI never stalls on
repeated failing calls.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any

MODEL = os.getenv("SYNTH_LLM_MODEL", "claude-opus-5-5")
_BREAKER_SECONDS = 300

_state: dict[str, Any] = {
    "mode": os.getenv("SYNTH_LLM_MODE", "auto").strip().lower() or "auto",
    "disabled_until": 0.0,
    "last_error": None,
    "calls": 0,
    "failures": 0,
}
_client: Any = None


def set_mode(mode: str) -> None:
    if mode not in ("auto", "off"):
        raise ValueError("LLM mode must be 'auto' or 'off'.")
    _state["mode"] = mode
    if mode == "auto":
        _state["disabled_until"] = 0.0


def sdk_installed() -> bool:
    try:
        import anthropic  # noqa: F401
    except ImportError:
        return False
    return True


def status() -> dict[str, Any]:
    """Human-readable provider status for the Settings page."""
    paused = time.time() < _state["disabled_until"]
    if _state["mode"] == "off":
        label = "Disabled (rule-based engine only)"
    elif not sdk_installed():
        label = "Unavailable: the anthropic package is not installed"
    elif not has_credentials():
        label = "No credentials found: run `ant auth login` or set ANTHROPIC_API_KEY, then restart the app"
    elif paused:
        label = "Paused after an error. Using the rule-based fallback"
    else:
        label = "Enabled. Claude is used when credentials are available"
    return {
        "mode": _state["mode"],
        "model": MODEL,
        "label": label,
        "active": is_enabled(),
        "last_error": _state["last_error"],
        "calls": _state["calls"],
        "failures": _state["failures"],
    }


def has_credentials() -> bool:
    """True when the SDK client resolved an API key, auth token or sign-in profile.

    Without one, every request fails with "Could not resolve authentication
    method", so the app reports that up front instead of after the first call.
    """
    if not sdk_installed():
        return False
    try:
        client = _get_client()
    except Exception:  # noqa: BLE001 - a broken config file must not crash the UI
        return False
    if not hasattr(client, "credentials"):
        return True  # an injected client (tests) handles its own auth
    return bool(getattr(client, "api_key", None) or getattr(client, "auth_token", None) or client.credentials)


def is_enabled() -> bool:
    return (_state["mode"] == "auto" and sdk_installed() and time.time() >= _state["disabled_until"]
            and has_credentials())


def _get_client():
    global _client
    if _client is None:
        import anthropic

        _client = anthropic.Anthropic(timeout=45.0, max_retries=1)
    return _client


def _trip(error: Exception) -> None:
    _state["failures"] += 1
    _state["last_error"] = f"{type(error).__name__}: {str(error)[:200]}"
    _state["disabled_until"] = time.time() + _BREAKER_SECONDS


def complete(system: str, prompt: str, max_tokens: int = 1024, effort: str = "low") -> str | None:
    """Return Claude's text reply, or ``None`` when the provider is unavailable."""
    if not is_enabled():
        return None
    try:
        import anthropic
    except ImportError:
        return None
    try:
        client = _get_client()
        _state["calls"] += 1
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_config={"effort": effort},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError,
            anthropic.NotFoundError, anthropic.RateLimitError,
            anthropic.APIConnectionError) as error:
        _trip(error)
        return None
    except anthropic.APIStatusError as error:
        _state["failures"] += 1
        _state["last_error"] = f"API error {error.status_code}: {str(error)[:200]}"
        if error.status_code >= 500 or error.status_code == 400:
            _trip(error)
        return None
    except anthropic.AnthropicError as error:
        _trip(error)
        return None
    except (TypeError, ValueError) as error:
        # The SDK raises TypeError when no credentials are configured
        # ("Could not resolve authentication method"), and TypeError/ValueError
        # for request shapes an older SDK version does not support.
        _trip(error)
        return None

    if response.stop_reason == "refusal":
        _state["last_error"] = "Request declined by the model; rule-based fallback used."
        return None
    text = "".join(block.text for block in response.content if block.type == "text").strip()
    return text or None


_PERSONA_SYSTEM = (
    "You are role-playing a synthetic research participant in a product-research "
    "simulation. Stay fully in character as the persona described in the user message. "
    "Answer in the first person, in 2-4 natural sentences, grounded in the persona's "
    "attributes and earlier answers. Do not mention that you are an AI or a simulation, "
    "and do not invent facts about the product beyond what the question states."
)


def _persona_brief(persona: dict[str, Any]) -> str:
    psychology = persona.get("psychology") or {}
    fields = {
        "name": persona.get("name"),
        "age": persona.get("age"),
        "occupation": persona.get("occupation"),
        "education": persona.get("education"),
        "location": persona.get("location"),
        "income_range_inr_per_month": persona.get("income_range"),
        "interests": persona.get("interests"),
        "shopping_preference": persona.get("shopping_preference"),
        "customer_segment": persona.get("customer_segment"),
        "behaviour": persona.get("behavior"),
        "decision_style": persona.get("decision_style"),
        "price_sensitivity": psychology.get("price_sensitivity", persona.get("price_sensitivity")),
        "brand_loyalty": psychology.get("brand_loyalty"),
        "technology_adoption": psychology.get("technology_adoption"),
        "trust_level": psychology.get("trust_level"),
        "impulse_buying": psychology.get("impulse_buying"),
        "purchase_motivation": psychology.get("purchase_motivation"),
        "big_five": psychology.get("big_five"),
    }
    return json.dumps({key: value for key, value in fields.items() if value is not None}, ensure_ascii=False)


def persona_answer(persona: dict[str, Any], question: str, memories: list[dict[str, Any]] | None = None) -> str | None:
    """Claude-generated in-character answer, or ``None`` to trigger fallback."""
    history = "\n".join(
        f"- Q: {item.get('questions') or item.get('question')}\n  A: {item.get('answer')}"
        for item in (memories or [])[-6:]
    ) or "(no earlier answers)"
    prompt = (
        f"<persona>{_persona_brief(persona)}</persona>\n"
        f"<earlier_answers>\n{history}\n</earlier_answers>\n"
        f"Interviewer question: {question.strip()}"
    )
    return complete(_PERSONA_SYSTEM, prompt, max_tokens=1024, effort="low")


def summarize(title: str, material: str, instructions: str) -> str | None:
    """Short analytical write-up (used for focus-group and report summaries)."""
    system = (
        "You are a senior UX research analyst. Write concise, evidence-based summaries of "
        "synthetic research data. Make clear that findings are hypotheses from simulated "
        "participants that need validation with real users."
    )
    prompt = f"{instructions}\n\n<{title}>\n{material}\n</{title}>"
    return complete(system, prompt, max_tokens=2048, effort="low")
