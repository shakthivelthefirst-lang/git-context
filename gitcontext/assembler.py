"""Minimal Active Context Window Assembler."""

from __future__ import annotations

from gitcontext.models import (
    ActiveContextWindow,
    CompressedRepresentation,
    MemoryClass,
)


class MinimalActiveContextWindowAssembler:
    """
    Reconstructs the minimal active context window from stored representations.
    Verbatim Anchors are ALWAYS included in full (deduplicated); Distilled State
    Summaries are included up to an optional token budget; Pruned Execution
    Ephemera are excluded.
    """

    def assemble(
        self,
        session_id: str,
        representations: list[CompressedRepresentation],
        topic_filter: str | None = None,
        max_tokens: int | None = None,
    ) -> ActiveContextWindow:
        filtered = [
            rep
            for rep in representations
            if topic_filter is None or rep.topic == topic_filter
        ]

        anchors = self._deduplicate(
            [rep for rep in filtered if rep.memory_class == MemoryClass.VERBATIM_ANCHOR]
        )
        summaries = self._deduplicate(
            [rep for rep in filtered if rep.memory_class == MemoryClass.DISTILLED_SUMMARY]
        )

        total_tokens = sum(rep.token_count for rep in anchors)
        selected_summaries: list[CompressedRepresentation] = []

        if max_tokens is None:
            selected_summaries = summaries
            total_tokens += sum(rep.token_count for rep in selected_summaries)
        else:
            # Keep most recent summaries that fit within remaining budget.
            remaining = max(0, max_tokens - total_tokens)
            kept_reversed: list[CompressedRepresentation] = []
            for rep in reversed(summaries):
                if rep.token_count <= remaining:
                    kept_reversed.append(rep)
                    remaining -= rep.token_count
            selected_summaries = list(reversed(kept_reversed))
            total_tokens += sum(rep.token_count for rep in selected_summaries)

        return ActiveContextWindow(
            session_id=session_id,
            topic_filter=topic_filter,
            verbatim_anchors=anchors,
            distilled_summaries=selected_summaries,
            total_tokens=total_tokens,
        )

    @staticmethod
    def _deduplicate(
        reps: list[CompressedRepresentation],
    ) -> list[CompressedRepresentation]:
        seen_keys: set[tuple[str, str]] = set()
        unique: list[CompressedRepresentation] = []
        for rep in reps:
            key = (rep.topic, rep.compressed_content)
            if key not in seen_keys:
                seen_keys.add(key)
                unique.append(rep)
        return unique
