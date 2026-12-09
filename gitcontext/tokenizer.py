"""Token counting utilities for GitContext-AI."""

from __future__ import annotations

import re
from typing import Protocol


class TokenCounter(Protocol):
    """Model-independent token counting interface."""

    counting_method: str

    def count_tokens(self, text: str) -> int:
        """Return the token count for the given text."""
        ...


class DeterministicTokenCounter:
    """
    Deterministic regex-based subword/punctuation token estimator.

    Splits text into alphanumeric word chunks (subdivided at ~4 characters to
    approximate BPE subword tokenization) and individual punctuation/symbol
    tokens. Produces reproducible, non-fabricated estimates with zero external
    dependencies.
    """

    counting_method: str = "estimated"
    _CHUNK_RE = re.compile(r"[A-Za-z0-9_]+|[^\w\s]", re.UNICODE)

    def __init__(self, chars_per_subword: int = 4) -> None:
        if chars_per_subword < 1:
            raise ValueError("chars_per_subword must be >= 1")
        self._chars_per_subword = chars_per_subword

    def count_tokens(self, text: str) -> int:
        if not text:
            return 0
        total = 0
        for match in self._CHUNK_RE.finditer(text):
            token = match.group(0)
            if token.isalnum() or "_" in token:
                # Approximate BPE subword splitting for longer identifiers/words.
                total += max(1, (len(token) + self._chars_per_subword - 1) // self._chars_per_subword)
            else:
                total += 1
        return total


class TiktokenCounter:
    """Optional exact tiktoken-backed counter when tiktoken is installed."""

    counting_method: str = "exact_tokenizer"

    def __init__(self, encoding_name: str = "cl100k_base") -> None:
        try:
            import tiktoken  # type: ignore[import-not-found]
        except ImportError as exc:
            raise ImportError(
                "tiktoken is not installed; use DeterministicTokenCounter instead."
            ) from exc
        self._encoding = tiktoken.get_encoding(encoding_name)

    def count_tokens(self, text: str) -> int:
        if not text:
            return 0
        return len(self._encoding.encode(text))


def get_default_token_counter() -> TokenCounter:
    """Return TiktokenCounter if available offline, else DeterministicTokenCounter."""
    try:
        return TiktokenCounter()
    except Exception:
        return DeterministicTokenCounter()
