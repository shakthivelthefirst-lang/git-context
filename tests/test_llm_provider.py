"""Phase 1.5 tests for model-independent LLMProviderAdapter and Groq integration."""

import io
import json
import socket
import unittest
import urllib.error

from gitcontext.config import GitContextConfig
from gitcontext.models import MemoryClass, StreamRecord
from gitcontext.providers import LLMProviderAdapter


class _FakeHTTPResponse:
    def __init__(self, payload: dict) -> None:
        self._data = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class TestLLMProviderAdapter(unittest.TestCase):
    def _groq_config(self, max_retries: int = 2) -> GitContextConfig:
        return GitContextConfig(
            llm_provider="groq",
            llm_api_key="gsk_test_secret_key_do_not_expose",
            llm_model="openai/gpt-oss-20b",
            llm_timeout_seconds=5.0,
            llm_max_retries=max_retries,
        )

    def test_groq_structured_json_classification_and_usage_normalization(self) -> None:
        captured_urls: list[str] = []

        def fake_urlopen(req, timeout=None):
            captured_urls.append(req.full_url)
            self.assertEqual(timeout, 5.0)
            self.assertIn("Bearer gsk_test_secret_key_do_not_expose", req.headers["Authorization"])
            return _FakeHTTPResponse(
                {
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps(
                                    {
                                        "memory_class": "DISTILLED_SUMMARY",
                                        "reason": "Milestone progress update.",
                                    }
                                )
                            }
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 42,
                        "completion_tokens": 18,
                        "total_tokens": 60,
                    },
                }
            )

        adapter = LLMProviderAdapter(
            self._groq_config(), urlopen_fn=fake_urlopen, sleep_fn=lambda _: None
        )
        rec = StreamRecord(
            session_id="s-groq",
            role="assistant",
            content="Completed database schema migration.",
            topic="db",
        )
        res = adapter.classify(rec)

        self.assertEqual(res.memory_class, MemoryClass.DISTILLED_SUMMARY)
        self.assertEqual(res.reason, "Milestone progress update.")
        self.assertEqual(captured_urls[0], "https://api.groq.com/openai/v1/chat/completions")
        self.assertIsNotNone(adapter.last_response)
        self.assertEqual(adapter.last_response.provider, "groq")
        self.assertEqual(adapter.last_response.model, "openai/gpt-oss-20b")
        self.assertEqual(adapter.last_response.total_tokens, 60)

    def test_retry_on_transient_503_then_succeeds(self) -> None:
        attempts = {"count": 0}

        def flaky_urlopen(req, timeout=None):
            attempts["count"] += 1
            if attempts["count"] == 1:
                raise urllib.error.HTTPError(
                    req.full_url, 503, "Service Unavailable", {}, io.BytesIO(b"")
                )
            return _FakeHTTPResponse(
                {
                    "choices": [{"message": {"content": "Summary: API retry succeeded."}}],
                    "usage": {"prompt_tokens": 20, "completion_tokens": 8, "total_tokens": 28},
                }
            )

        adapter = LLMProviderAdapter(
            self._groq_config(max_retries=2),
            urlopen_fn=flaky_urlopen,
            sleep_fn=lambda _: None,
        )
        rec = StreamRecord(
            session_id="s-retry",
            role="assistant",
            content="Long status update about retry handling.",
            topic="net",
        )
        summary = adapter.summarize(rec)

        self.assertEqual(attempts["count"], 2)
        self.assertEqual(summary, "Summary: API retry succeeded.")
        self.assertEqual(adapter.last_response.attempts, 2)

    def test_timeout_and_invalid_json_fall_back_safely_without_key_leak(self) -> None:
        def timeout_urlopen(req, timeout=None):
            raise socket.timeout("timed out")

        adapter_timeout = LLMProviderAdapter(
            self._groq_config(max_retries=1),
            urlopen_fn=timeout_urlopen,
            sleep_fn=lambda _: None,
        )
        rec = StreamRecord(
            session_id="s-err",
            role="assistant",
            content="Objective: verify safe fallback on timeout.",
            topic="net",
        )
        with self.assertLogs("gitcontext.providers", level="WARNING") as cm:
            res = adapter_timeout.classify(rec)
        self.assertEqual(res.memory_class, MemoryClass.DISTILLED_SUMMARY)
        self.assertNotIn("gsk_test_secret_key", "\n".join(cm.output))

        def invalid_json_urlopen(req, timeout=None):
            return _FakeHTTPResponse(
                {"choices": [{"message": {"content": "NOT_VALID_JSON"}}]}
            )

        adapter_bad = LLMProviderAdapter(
            self._groq_config(max_retries=0),
            urlopen_fn=invalid_json_urlopen,
            sleep_fn=lambda _: None,
        )
        res_bad = adapter_bad.classify(rec)
        self.assertEqual(res_bad.memory_class, MemoryClass.DISTILLED_SUMMARY)

    def test_verbatim_anchor_never_delegated_to_remote_llm(self) -> None:
        called = {"count": 0}

        def fail_if_called(req, timeout=None):
            called["count"] += 1
            raise AssertionError("Remote LLM should not be called for Verbatim Anchors")

        adapter = LLMProviderAdapter(self._groq_config(), urlopen_fn=fail_if_called)
        anchor = StreamRecord(
            session_id="s-anchor",
            role="user",
            content="Never expose API keys in logs.",
            topic="security",
        )
        res = adapter.classify(anchor)
        self.assertEqual(res.memory_class, MemoryClass.VERBATIM_ANCHOR)
        self.assertEqual(called["count"], 0)


if __name__ == "__main__":
    unittest.main()
