"""Provider-agnostic LLM & 768-dim embedding gateway (primary: Google Gemini REST, optional: Hugging Face)."""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
import re
import time
from typing import Any, Protocol, TypeVar
import urllib.error
import urllib.request
import uuid

from django.conf import settings
from pydantic import BaseModel, ValidationError

from apps.adminops.models import LlmCallLog, LlmCallStatus
from apps.llm.exceptions import LlmInvocationError, LlmSchemaError
from apps.llm.prompts import render_prompt

TModel = TypeVar("TModel", bound=BaseModel)


def extract_json_text(raw: str) -> str:
    """Strip markdown code fences or prose around JSON object output."""
    text = (raw or "").strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL | re.IGNORECASE)
    if fence:
        return fence.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        return text[start : end + 1]
    return text


def l2_normalize(vec: list[float]) -> list[float]:
    """L2-normalize an embedding vector for Cosine similarity in Qdrant."""
    norm = math.sqrt(sum(float(x) * float(x) for x in vec))
    if norm <= 0.0:
        return [0.0 for _ in vec]
    return [float(x) / norm for x in vec]


def _pool_feature_vector(payload: Any) -> list[float]:
    """Normalize Hugging Face feature-extraction response shapes into a single 1D float vector."""
    if not isinstance(payload, list) or not payload:
        raise LlmInvocationError("Empty embedding response from Hugging Face.")
    if isinstance(payload[0], (int, float)):
        return l2_normalize([float(x) for x in payload])
    if isinstance(payload[0], list):
        if payload[0] and isinstance(payload[0][0], (int, float)):
            dim = len(payload[0])
            sums = [0.0] * dim
            for row in payload:
                for idx, val in enumerate(row):
                    sums[idx] += float(val)
            return l2_normalize([s / len(payload) for s in sums])
    raise LlmInvocationError("Unexpected nested shape in Hugging Face embedding payload.")


@dataclass(frozen=True)
class GatewayResult:
    parsed: BaseModel
    model: str
    tokens_in: int
    tokens_out: int
    latency_ms: int
    status: str


class LlmGateway(Protocol):
    def model_for_purpose(self, purpose: str) -> str:
        """Return configured model code for GENERATOR, VALIDATOR, JUDGE, or HINT."""

    def call_structured(
        self,
        *,
        purpose: str,
        prompt: str,
        response_model: type[TModel],
        system_instruction: str = "",
        attempt=None,
        prompt_version: str = "v1",
        max_tokens: int = 4096,
        max_retries: int = 2,
    ) -> GatewayResult:
        """Invoke LLM with schema validation, repair-once, retries, and DB logging."""

    def embed_text(self, text: str, attempt=None) -> list[float]:
        """Generate L2-normalized 768-dim embedding vector for Qdrant."""


class _BaseHttpGateway:
    """Shared HTTP transport, JSON repair-once + retry loop, and LlmCallLog auditing."""

    provider_label = "LLM"
    timeout_seconds: int = 45

    def model_for_purpose(self, purpose: str) -> str:
        raise NotImplementedError

    def fallback_model_for_purpose(self, purpose: str) -> str:
        return self.model_for_purpose(purpose)

    def _chat_once(
        self,
        *,
        model: str,
        system_instruction: str,
        user_prompt: str,
        max_tokens: int,
    ) -> tuple[str, int, int]:
        raise NotImplementedError

    def _post_json(self, url: str, body: dict[str, Any], headers: dict[str, str]) -> Any:
        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json", **headers},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="ignore")[:300]
            raise LlmInvocationError(f"{self.provider_label} HTTP {exc.code}: {err_body}") from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise LlmInvocationError(f"{self.provider_label} transport/parse failure: {exc}") from exc

    def call_structured(
        self,
        *,
        purpose: str,
        prompt: str,
        response_model: type[TModel],
        system_instruction: str = "",
        attempt=None,
        prompt_version: str = "v1",
        max_tokens: int = 4096,
        max_retries: int = 2,
    ) -> GatewayResult:
        model = self.model_for_purpose(purpose)
        correlation_id = uuid.uuid4()
        schema_str = json.dumps(response_model.model_json_schema(), indent=2)
        enriched_prompt = f"{prompt}\n\nTarget JSON Schema:\n{schema_str}"
        last_exc: Exception | None = None

        for attempt_idx in range(max_retries + 1):
            active_model = (
                self.fallback_model_for_purpose(purpose)
                if attempt_idx > 0
                else model
            )
            t0 = time.monotonic()
            tok_in = 0
            tok_out = 0
            call_status = LlmCallStatus.SUCCESS
            try:
                raw_text, tok_in, tok_out = self._chat_once(
                    model=active_model,
                    system_instruction=system_instruction,
                    user_prompt=enriched_prompt,
                    max_tokens=max_tokens,
                )
                try:
                    parsed = response_model.model_validate_json(extract_json_text(raw_text))
                except (ValidationError, ValueError) as first_err:
                    # Repair once before consuming a full retry
                    repair_prompt = render_prompt(
                        "repair_json",
                        version="v1",
                        validation_error=str(first_err),
                        target_schema=schema_str,
                        raw_output=raw_text[:4000],
                    )
                    repaired_text, r_in, r_out = self._chat_once(
                        model=active_model,
                        system_instruction="Output ONLY valid JSON conforming strictly to the schema.",
                        user_prompt=repair_prompt,
                        max_tokens=max_tokens,
                    )
                    tok_in += r_in
                    tok_out += r_out
                    parsed = response_model.model_validate_json(extract_json_text(repaired_text))
                    call_status = LlmCallStatus.REPAIRED

                latency_ms = max(1, int((time.monotonic() - t0) * 1000))
                LlmCallLog.objects.create(
                    attempt=attempt,
                    purpose=purpose,
                    model=active_model,
                    prompt_version=prompt_version,
                    tokens_in=tok_in,
                    tokens_out=tok_out,
                    latency_ms=latency_ms,
                    status=call_status,
                    correlation_id=correlation_id,
                )
                return GatewayResult(
                    parsed=parsed,
                    model=active_model,
                    tokens_in=tok_in,
                    tokens_out=tok_out,
                    latency_ms=latency_ms,
                    status=call_status,
                )
            except (LlmInvocationError, ValidationError, ValueError) as exc:
                last_exc = exc
                latency_ms = max(1, int((time.monotonic() - t0) * 1000))
                LlmCallLog.objects.create(
                    attempt=attempt,
                    purpose=purpose,
                    model=active_model,
                    prompt_version=prompt_version,
                    tokens_in=tok_in,
                    tokens_out=tok_out,
                    latency_ms=latency_ms,
                    status=LlmCallStatus.FAILED,
                    error_message=str(exc)[:1000],
                    correlation_id=correlation_id,
                )
                if attempt_idx >= max_retries:
                    break

        if isinstance(last_exc, (ValidationError, ValueError)):
            raise LlmSchemaError(f"{purpose} failed schema validation after repair & retries: {last_exc}") from last_exc
        raise LlmInvocationError(f"{purpose} failed after retries: {last_exc}") from last_exc


class GeminiRestGateway(_BaseHttpGateway):
    """Google Gemini Developer REST API client using stdlib urllib (free-tier compatible)."""

    provider_label = "Gemini"

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout_seconds: int | None = None,
    ) -> None:
        self.api_key = (api_key if api_key is not None else settings.GEMINI_API_KEY).strip()
        self.base_url = (base_url or settings.GEMINI_BASE_URL).rstrip("/")
        self.timeout_seconds = timeout_seconds or settings.LLM_TIMEOUT_SECONDS

    def model_for_purpose(self, purpose: str) -> str:
        mapping = {
            "GENERATOR": settings.GEMINI_GENERATOR_MODEL,
            "HINT": settings.GEMINI_HINT_MODEL,
            "VALIDATOR": settings.GEMINI_VALIDATOR_MODEL,
            "JUDGE": settings.GEMINI_JUDGE_MODEL,
            "REPAIR": settings.GEMINI_GENERATOR_MODEL,
        }
        return mapping.get(purpose.upper(), settings.GEMINI_JUDGE_MODEL)

    def fallback_model_for_purpose(self, purpose: str) -> str:
        return settings.GEMINI_GENERATOR_MODEL or "gemini-3.5-flash-lite"

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise LlmInvocationError("GEMINI_API_KEY is not configured.")
        return {"x-goog-api-key": self.api_key}

    def _chat_once(
        self,
        *,
        model: str,
        system_instruction: str,
        user_prompt: str,
        max_tokens: int,
    ) -> tuple[str, int, int]:
        payload: dict[str, Any] = {
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "maxOutputTokens": max_tokens,
            },
        }
        if system_instruction:
            payload["system_instruction"] = {"parts": [{"text": system_instruction}]}

        url = f"{self.base_url}/models/{model}:generateContent"
        raw_resp = self._post_json(url, payload, self._headers())
        candidates = raw_resp.get("candidates") or []
        if not candidates:
            raise LlmInvocationError("Gemini generateContent returned zero candidates.")
        parts = ((candidates[0].get("content") or {}).get("parts")) or []
        content = "".join(str(p.get("text") or "") for p in parts if not p.get("thought"))
        if not content:
            content = "".join(str(p.get("text") or "") for p in parts if p.get("text"))
        if not content.strip():
            finish_reason = candidates[0].get("finishReason", "UNKNOWN")
            raise LlmInvocationError(f"Gemini returned empty text content (finishReason={finish_reason}).")
        usage = raw_resp.get("usageMetadata") or {}
        return (
            content,
            int(usage.get("promptTokenCount", 0)),
            int(usage.get("candidatesTokenCount", 0)),
        )

    def embed_text(self, text: str, attempt=None) -> list[float]:
        t0 = time.monotonic()
        correlation_id = uuid.uuid4()
        model = settings.GEMINI_EMBEDDING_MODEL
        dim = int(getattr(settings, "EMBEDDING_DIMENSION", 768))
        try:
            url = f"{self.base_url}/models/{model}:embedContent"
            raw = self._post_json(
                url,
                {
                    "model": f"models/{model}",
                    "content": {"parts": [{"text": text[:8000]}]},
                    "outputDimensionality": dim,
                },
                self._headers(),
            )
            values = ((raw.get("embedding") or {}).get("values")) or []
            if not values:
                raise LlmInvocationError("Gemini embedContent returned empty vector values.")
            vec = l2_normalize([float(x) for x in values])
            usage = raw.get("usageMetadata") or {}
            LlmCallLog.objects.create(
                attempt=attempt,
                purpose="EMBEDDING",
                model=model,
                prompt_version="v1",
                tokens_in=int(usage.get("promptTokenCount", 0)),
                latency_ms=max(1, int((time.monotonic() - t0) * 1000)),
                status=LlmCallStatus.SUCCESS,
                correlation_id=correlation_id,
            )
            return vec
        except Exception as exc:
            LlmCallLog.objects.create(
                attempt=attempt,
                purpose="EMBEDDING",
                model=model,
                prompt_version="v1",
                latency_ms=max(1, int((time.monotonic() - t0) * 1000)),
                status=LlmCallStatus.FAILED,
                error_message=str(exc)[:1000],
                correlation_id=correlation_id,
            )
            raise


class HuggingFaceGateway(_BaseHttpGateway):
    """Optional Hugging Face Inference Providers HTTP client using stdlib urllib."""

    provider_label = "HF"

    def __init__(
        self,
        *,
        api_token: str | None = None,
        router_base_url: str | None = None,
        embedding_url: str | None = None,
        timeout_seconds: int | None = None,
    ) -> None:
        self.api_token = (api_token if api_token is not None else settings.HF_TOKEN).strip()
        self.router_base_url = (router_base_url or settings.HF_ROUTER_BASE_URL).rstrip("/")
        self.embedding_url = embedding_url or settings.HF_EMBEDDING_URL
        self.timeout_seconds = timeout_seconds or settings.LLM_TIMEOUT_SECONDS

    def model_for_purpose(self, purpose: str) -> str:
        mapping = {
            "GENERATOR": settings.HF_GENERATOR_MODEL,
            "HINT": settings.HF_HINT_MODEL,
            "VALIDATOR": settings.HF_VALIDATOR_MODEL,
            "JUDGE": settings.HF_JUDGE_MODEL,
            "REPAIR": settings.HF_GENERATOR_MODEL,
        }
        return mapping.get(purpose.upper(), settings.HF_JUDGE_MODEL)

    def _headers(self) -> dict[str, str]:
        if not self.api_token:
            raise LlmInvocationError("HF_TOKEN is not configured.")
        return {"Authorization": f"Bearer {self.api_token}"}

    def _chat_once(
        self,
        *,
        model: str,
        system_instruction: str,
        user_prompt: str,
        max_tokens: int,
    ) -> tuple[str, int, int]:
        messages = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": user_prompt})

        payload = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "stream": False,
        }
        raw_resp = self._post_json(f"{self.router_base_url}/chat/completions", payload, self._headers())
        choices = raw_resp.get("choices") or []
        if not choices:
            raise LlmInvocationError("HF chat completion returned zero choices.")
        content = str((choices[0].get("message") or {}).get("content") or "")
        usage = raw_resp.get("usage") or {}
        return content, int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0))

    def embed_text(self, text: str, attempt=None) -> list[float]:
        t0 = time.monotonic()
        correlation_id = uuid.uuid4()
        try:
            raw = self._post_json(
                self.embedding_url,
                {"inputs": text[:4000], "options": {"wait_for_model": True}},
                self._headers(),
            )
            vec = _pool_feature_vector(raw)
            LlmCallLog.objects.create(
                attempt=attempt,
                purpose="EMBEDDING",
                model=settings.HF_EMBEDDING_MODEL,
                prompt_version="v1",
                latency_ms=max(1, int((time.monotonic() - t0) * 1000)),
                status=LlmCallStatus.SUCCESS,
                correlation_id=correlation_id,
            )
            return vec
        except Exception as exc:
            LlmCallLog.objects.create(
                attempt=attempt,
                purpose="EMBEDDING",
                model=settings.HF_EMBEDDING_MODEL,
                prompt_version="v1",
                latency_ms=max(1, int((time.monotonic() - t0) * 1000)),
                status=LlmCallStatus.FAILED,
                error_message=str(exc)[:1000],
                correlation_id=correlation_id,
            )
            raise


def get_llm_gateway() -> LlmGateway | None:
    """Return active LLM gateway (Gemini primary when GEMINI_API_KEY set, HF optional, else None)."""
    provider = (getattr(settings, "LLM_PROVIDER", "gemini") or "gemini").strip().lower()
    gemini_key = getattr(settings, "GEMINI_API_KEY", "").strip()
    hf_token = getattr(settings, "HF_TOKEN", "").strip()

    if provider == "huggingface":
        if hf_token:
            return HuggingFaceGateway()
        if gemini_key:
            return GeminiRestGateway()
        return None

    if gemini_key:
        return GeminiRestGateway()
    if hf_token:
        return HuggingFaceGateway()
    return None
