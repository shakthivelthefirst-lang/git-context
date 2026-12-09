"""Model-independent classification and summarization providers."""

from __future__ import annotations

import json
import logging
import re
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Protocol

from gitcontext.config import GitContextConfig
from gitcontext.models import MemoryClass, StreamRecord

logger = logging.getLogger("gitcontext.providers")


@dataclass(frozen=True)
class ProviderResponse:
    """Normalized provider-independent LLM response with optional API usage."""

    text: str
    provider: str
    model: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    attempts: int = 1
    used_fallback: bool = False


@dataclass(frozen=True)
class ClassificationResult:
    """Result returned by a MemoryClassifier."""

    memory_class: MemoryClass
    reason: str


class MemoryClassifier(Protocol):
    """Interface for classifying a StreamRecord into one of the three memory classes."""

    def classify(self, record: StreamRecord) -> ClassificationResult:
        ...


class MemorySummarizer(Protocol):
    """Interface for distilling milestones and extracting pre-prune notes."""

    def summarize(self, record: StreamRecord) -> str:
        ...

    def extract_milestone(self, record: StreamRecord) -> str | None:
        ...


class RuleBasedClassifier:
    """Deterministic, offline classifier for the three GitContext-AI memory classes."""

    _ANCHOR_PATTERNS = re.compile(
        r"\b(must|never|always|do not|don't|safety|constraint|constraints|"
        r"require|required|strictly|prefer|preference|permanent|policy|rule|"
        r"forbidden|prohibited|keep exact)\b",
        re.IGNORECASE,
    )
    _TOOL_ROLES = {"tool", "tool_output", "tool_result", "observation", "log", "debug"}
    _EPHEMERA_PATTERNS = re.compile(
        r"(traceback \(most recent call last\)|^\s*\{.*\}\s*$|http/\d\.\d|"
        r"command exited with code|stdout:|stderr:|listing directory|"
        r"downloading |installing |fetching |progress:\s*\d+%)",
        re.IGNORECASE | re.MULTILINE,
    )

    def classify(self, record: StreamRecord) -> ClassificationResult:
        meta = record.metadata or {}
        if meta.get("is_anchor") is True:
            return ClassificationResult(
                MemoryClass.VERBATIM_ANCHOR,
                "Explicitly marked as a permanent anchor via metadata.",
            )
        if meta.get("ephemeral") is True:
            return ClassificationResult(
                MemoryClass.PRUNED_EPHEMERA,
                "Explicitly marked as disposable execution ephemera via metadata.",
            )

        role = record.role.lower().strip()
        content = record.content.strip()

        if role == "system":
            return ClassificationResult(
                MemoryClass.VERBATIM_ANCHOR,
                "System instruction classified as Verbatim Anchor to preserve core directives word-for-word.",
            )

        if role == "user" and self._ANCHOR_PATTERNS.search(content):
            return ClassificationResult(
                MemoryClass.VERBATIM_ANCHOR,
                "User instruction contains permanent constraint, preference, or safety directive.",
            )

        if role in self._TOOL_ROLES:
            return ClassificationResult(
                MemoryClass.PRUNED_EPHEMERA,
                f"Raw '{role}' payload classified as Pruned Execution Ephemera for garbage collection.",
            )

        if self._EPHEMERA_PATTERNS.search(content) and len(content) > 120:
            return ClassificationResult(
                MemoryClass.PRUNED_EPHEMERA,
                "Verbose raw execution/log output classified as Pruned Execution Ephemera.",
            )

        return ClassificationResult(
            MemoryClass.DISTILLED_SUMMARY,
            "Conversational or milestone record classified as Distilled State Summary.",
        )


class ExtractiveSummarizer:
    """
    Deterministic offline summarizer preserving objectives, decisions,
    milestones, direction changes, unresolved tasks, and constraints.
    """

    _SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
    _PRIORITY_RE = re.compile(
        r"\b(objective|goal|decide|decided|decision|milestone|completed|done|"
        r"implemented|fixed|verified|constraint|must|never|prefer|next|status|"
        r"result|error|failed|unresolved|pending|remaining|todo|blocked|"
        r"instead|switched|changed|pivot|replaced|supersedes)\b",
        re.IGNORECASE,
    )

    def __init__(self, max_chars: int = 360) -> None:
        self._max_chars = max_chars

    def summarize(self, record: StreamRecord) -> str:
        text = " ".join(record.content.split())
        if len(text) <= self._max_chars:
            return f"[{record.role}] {text}"

        sentences = [s.strip() for s in self._SENTENCE_SPLIT_RE.split(record.content) if s.strip()]
        seen: set[str] = set()
        unique_sentences: list[str] = []
        for s in sentences:
            norm = " ".join(s.lower().split())
            if norm not in seen:
                seen.add(norm)
                unique_sentences.append(s)

        priority = [s for s in unique_sentences if self._PRIORITY_RE.search(s)]
        selected = priority if priority else unique_sentences

        summary_parts: list[str] = []
        current_len = 0
        for sentence in selected:
            clean = " ".join(sentence.split())
            if current_len + len(clean) + 1 > self._max_chars:
                if not summary_parts:
                    summary_parts.append(clean[: self._max_chars - 3].rstrip() + "...")
                break
            summary_parts.append(clean)
            current_len += len(clean) + 1

        summary_text = " ".join(summary_parts) if summary_parts else text[: self._max_chars - 3] + "..."
        return f"[{record.role}] {summary_text}"

    def extract_milestone(self, record: StreamRecord) -> str | None:
        """Extract a concise milestone note from disposable tool output before pruning."""
        lines = [ln.strip() for ln in record.content.splitlines() if ln.strip()]
        for line in lines:
            if self._PRIORITY_RE.search(line):
                clean = " ".join(line.split())
                if len(clean) > 160:
                    clean = clean[:157] + "..."
                return f"Milestone from pruned {record.role}: {clean}"
        return None


class LLMProviderAdapter:
    """
    Model-independent adapter supporting offline, Groq (including openai/gpt-oss-20b),
    Gemini, OpenAI-compatible, and Anthropic endpoints configured via .env.
    Includes retry/backoff, timeout handling, normalized ProviderResponse, and
    safe fallback without ever logging API keys.
    """

    _GROQ_BASE_URL = "https://api.groq.com/openai/v1"
    _DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"

    def __init__(
        self,
        config: GitContextConfig,
        fallback_classifier: MemoryClassifier | None = None,
        fallback_summarizer: MemorySummarizer | None = None,
        urlopen_fn=None,
        sleep_fn=None,
    ) -> None:
        self._config = config
        self._fallback_classifier = fallback_classifier or RuleBasedClassifier()
        self._fallback_summarizer = fallback_summarizer or ExtractiveSummarizer()
        self._urlopen = urlopen_fn or urllib.request.urlopen
        self._sleep = sleep_fn or time.sleep
        self.last_response: ProviderResponse | None = None
        self.usage_history: list[ProviderResponse] = []

    @property
    def is_remote_enabled(self) -> bool:
        return self._config.llm_provider != "offline" and bool(self._config.llm_api_key)

    def classify(self, record: StreamRecord) -> ClassificationResult:
        # Invariant: deterministic Verbatim Anchor protection always runs first.
        rule_result = self._fallback_classifier.classify(record)
        if rule_result.memory_class == MemoryClass.VERBATIM_ANCHOR:
            return rule_result
        if not self.is_remote_enabled:
            return rule_result

        prompt = (
            "Classify this agent memory record into exactly one of: "
            "VERBATIM_ANCHOR, DISTILLED_SUMMARY, PRUNED_EPHEMERA. "
            'Respond ONLY with JSON: {"memory_class": "...", "reason": "..."}.\n'
            f"Role: {record.role}\nTopic: {record.topic}\nContent: {record.content}"
        )
        try:
            resp = self._call_with_retry(prompt)
            self._record_response(resp)
            data = json.loads(self._extract_json_object(resp.text))
            cls_name = str(data.get("memory_class", "")).strip().upper()
            reason = str(data.get("reason", "")).strip()
            if not reason:
                raise ValueError("Empty reason in structured classification JSON")
            return ClassificationResult(MemoryClass(cls_name), reason)
        except Exception as exc:
            logger.warning(
                "Remote classification failed (%s); using rule-based fallback.",
                type(exc).__name__,
            )
            return rule_result

    def summarize(self, record: StreamRecord) -> str:
        if not self.is_remote_enabled:
            return self._fallback_summarizer.summarize(record)
        prompt = (
            "Summarize this agent record concisely (max 2 sentences), preserving "
            "current objective, decisions, progress, unresolved tasks, and constraints:\n"
            f"Role: {record.role}\nTopic: {record.topic}\nContent: {record.content}"
        )
        try:
            resp = self._call_with_retry(prompt)
            self._record_response(resp)
            summary = resp.text.strip()
            return summary or self._fallback_summarizer.summarize(record)
        except Exception as exc:
            logger.warning(
                "Remote summarization failed (%s); using extractive fallback.",
                type(exc).__name__,
            )
            return self._fallback_summarizer.summarize(record)

    def extract_milestone(self, record: StreamRecord) -> str | None:
        return self._fallback_summarizer.extract_milestone(record)

    def _record_response(self, resp: ProviderResponse) -> None:
        self.last_response = resp
        self.usage_history.append(resp)

    @staticmethod
    def _extract_json_object(text: str) -> str:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            return text[start : end + 1]
        return text

    def _call_with_retry(self, prompt: str) -> ProviderResponse:
        max_attempts = 1 + self._config.llm_max_retries
        last_exc: Exception | None = None
        for attempt in range(1, max_attempts + 1):
            try:
                resp = self._call_provider(prompt)
                return ProviderResponse(
                    text=resp.text,
                    provider=resp.provider,
                    model=resp.model,
                    prompt_tokens=resp.prompt_tokens,
                    completion_tokens=resp.completion_tokens,
                    total_tokens=resp.total_tokens,
                    attempts=attempt,
                    used_fallback=False,
                )
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, socket.timeout) as exc:
                last_exc = exc
                status = getattr(exc, "code", None)
                retriable = status in (429, 500, 502, 503, 504) or status is None
                if attempt < max_attempts and retriable:
                    backoff = 0.25 * (2 ** (attempt - 1))
                    logger.info(
                        "Transient provider error (attempt %d/%d); retrying in %.2fs.",
                        attempt,
                        max_attempts,
                        backoff,
                    )
                    self._sleep(backoff)
                    continue
                break
        assert last_exc is not None
        raise RuntimeError(f"Provider call failed after {max_attempts} attempts: {type(last_exc).__name__}")

    def _call_provider(self, prompt: str) -> ProviderResponse:
        provider = self._config.llm_provider
        api_key = self._config.llm_api_key

        if provider in ("openai", "groq"):
            default_base = (
                self._GROQ_BASE_URL if provider == "groq" else "https://api.openai.com/v1"
            )
            default_model = (
                self._DEFAULT_GROQ_MODEL if provider == "groq" else "gpt-4o-mini"
            )
            base = (self._config.llm_base_url or default_base).rstrip("/")
            url = f"{base}/chat/completions"
            model = self._config.llm_model or default_model
            payload = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0,
            }
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            }
            resp = self._post_json(url, payload, headers)
            text = resp["choices"][0]["message"]["content"]
            usage = resp.get("usage") or {}
            return ProviderResponse(
                text=text,
                provider=provider,
                model=model,
                prompt_tokens=usage.get("prompt_tokens"),
                completion_tokens=usage.get("completion_tokens"),
                total_tokens=usage.get("total_tokens"),
            )

        if provider == "gemini":
            model = self._config.llm_model or "gemini-2.0-flash"
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent"
            )
            payload = {"contents": [{"parts": [{"text": prompt}]}]}
            headers = {
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            }
            resp = self._post_json(url, payload, headers)
            text = resp["candidates"][0]["content"]["parts"][0]["text"]
            usage = resp.get("usageMetadata") or {}
            return ProviderResponse(
                text=text,
                provider=provider,
                model=model,
                prompt_tokens=usage.get("promptTokenCount"),
                completion_tokens=usage.get("candidatesTokenCount"),
                total_tokens=usage.get("totalTokenCount"),
            )

        if provider == "anthropic":
            url = "https://api.anthropic.com/v1/messages"
            model = self._config.llm_model or "claude-3-5-haiku-latest"
            payload = {
                "model": model,
                "max_tokens": 256,
                "messages": [{"role": "user", "content": prompt}],
            }
            headers = {
                "Content-Type": "application/json",
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
            }
            resp = self._post_json(url, payload, headers)
            text = resp["content"][0]["text"]
            usage = resp.get("usage") or {}
            in_tok = usage.get("input_tokens")
            out_tok = usage.get("output_tokens")
            total = (in_tok + out_tok) if (in_tok is not None and out_tok is not None) else None
            return ProviderResponse(
                text=text,
                provider=provider,
                model=model,
                prompt_tokens=in_tok,
                completion_tokens=out_tok,
                total_tokens=total,
            )

        raise ValueError(f"Unsupported LLM_PROVIDER: {provider}")

    def _post_json(self, url: str, payload: dict, headers: dict[str, str]) -> dict:
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        with self._urlopen(req, timeout=self._config.llm_timeout_seconds) as resp:
            return json.loads(resp.read().decode("utf-8"))
