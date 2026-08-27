from __future__ import annotations

import re
import time

import httpx

from .types import GenerationResult, RetrievedChunk


class ExtractiveGenerator:
    """Zero-service baseline that composes retrieved evidence without an LLM."""

    def generate(self, question: str, context: list[RetrievedChunk], **_: object) -> GenerationResult:
        started = time.perf_counter()
        parts: list[str] = []
        for idx, item in enumerate(context[:3], 1):
            sentence = re.split(r"(?<=[.!?])\s+", item.chunk.text.strip())[0][:500]
            if sentence:
                parts.append(f"{sentence} [{idx}]")
        answer = " ".join(parts) if parts else "No sufficiently relevant context was retrieved."
        return GenerationResult(
            answer=answer,
            prompt_tokens=sum(len(result.chunk.text.split()) for result in context),
            completion_tokens=len(answer.split()),
            latency_ms=(time.perf_counter() - started) * 1000,
            model="extractive-evidence-baseline",
        )


class OllamaGenerator:
    def __init__(self, base_url: str, model: str, timeout: float = 90.0):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def generate(
        self,
        question: str,
        context: list[RetrievedChunk],
        temperature: float,
        prompt_template: str,
        **_: object,
    ) -> GenerationResult:
        numbered = "\n\n".join(
            f"[{idx}] {result.chunk.document_name}\n{result.chunk.text}"
            for idx, result in enumerate(context, 1)
        )
        prompt = prompt_template.replace("{question}", question).replace("{context}", numbered)
        started = time.perf_counter()
        try:
            with httpx.Client(timeout=self.timeout, trust_env=False) as client:
                response = client.post(
                    f"{self.base_url}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "stream": False,
                        "options": {"temperature": temperature},
                    },
                )
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise RuntimeError(f"Ollama generation failed: {exc}") from exc

        answer = str(payload.get("response", "")).strip()
        if not answer:
            raise RuntimeError("Ollama returned an empty response")
        return GenerationResult(
            answer=answer,
            prompt_tokens=_optional_int(payload.get("prompt_eval_count")),
            completion_tokens=_optional_int(payload.get("eval_count")),
            latency_ms=(time.perf_counter() - started) * 1000,
            model=self.model,
        )


def _optional_int(value: object) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
