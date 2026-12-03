"""Shared, closed-list routes for Beast's chat UI."""
import os
from beast_runner import execute, GEMMA_FREE_MODELS
from direct_providers import status
from free_model_pool import request, free_models


def capabilities():
    direct = [name for name, state in status().items()
              if state == "configured_unverified_live"]
    pool = bool(os.getenv("OPENROUTER_API_KEY"))
    models = []
    error = None
    if pool:
        try:
            models = free_models(request("models").get("data", []))
        except (ValueError, AttributeError, TypeError):
            error = "OpenRouter free model catalog temporarily unavailable"
    google = bool(os.getenv("GEMINI_API_KEY")) and os.getenv("BEAST_GEMINI_ENABLED") == "1"
    return {
        "gemini_configured": google,
        "gemma_models": list(GEMMA_FREE_MODELS) if google else [],
        "openrouter_configured": pool,
        "auto_free_configured": pool or google,
        "openrouter_models": models,
        "openrouter_catalog_error": error,
        "direct_configured_unverified": direct,
    }


def parse_task(payload):
    if not isinstance(payload, dict):
        raise ValueError("Invalid request")
    prompt = payload.get("prompt")
    mode = payload.get("mode", "gemini")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20000:
        raise ValueError("Enter a question of up to 20,000 characters")
    if mode in ("gemini", "free_pool", "free_auto", "auto_free"):
        return {"kind": mode, "prompt": prompt}
    if isinstance(mode, str) and mode.startswith("gemma:"):
        model = mode.removeprefix("gemma:")
        if model not in GEMMA_FREE_MODELS:
            raise ValueError("Only free Gemma 4 models are supported")
        return {"kind": "gemma", "prompt": prompt, "model": model}
    if isinstance(mode, str) and mode.startswith("openrouter:"):
        model = mode.removeprefix("openrouter:")
        if not model or len(model) > 180 or not model.endswith(":free"):
            raise ValueError("Only verified free OpenRouter models are supported")
        # The runner checks the exact ID against the fresh, zero-price catalog.
        return {"kind": "free_pool", "prompt": prompt, "count": 1, "models": [model]}
    if isinstance(mode, str) and mode.startswith("direct:"):
        provider = mode.removeprefix("direct:")
        if status().get(provider) != "configured_unverified_live":
            raise ValueError("Direct provider is not configured for verified free access")
        return {"kind": "direct_ai", "prompt": prompt, "provider": provider}
    raise ValueError("Choose a supported AI route")


def run_chat(task):
    if task["kind"] in ("gemini", "gemma") and not os.getenv("GEMINI_API_KEY"):
        return 503, {"ok": False, "error": "Gemini credential is not configured"}
    if task["kind"] in ("free_pool", "free_auto") and not os.getenv("OPENROUTER_API_KEY"):
        return 503, {"ok": False, "error": "OpenRouter credential is not configured"}
    result = execute(task)
    return (200 if result["ok"] else 502), result
