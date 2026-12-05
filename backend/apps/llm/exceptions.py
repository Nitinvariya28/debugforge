"""Exceptions raised by LLM gateway invocations and schema repair failures."""


class LlmInvocationError(Exception):
    """Raised when the upstream LLM/embedding HTTP endpoint fails after retries."""


class LlmSchemaError(Exception):
    """Raised when model output cannot satisfy Pydantic schema even after repair."""
