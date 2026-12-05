"""Global pytest isolation preventing live external LLM network calls unless explicitly opted in."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _isolate_live_llm_keys(settings):
    """Clear .env LLM keys per test so offline tests stay deterministic and never spend live quota."""
    settings.GEMINI_API_KEY = ""
    settings.HF_TOKEN = ""
