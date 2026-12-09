"""Compression Arbiter: transparent, non-silent memory compression decisions."""

from __future__ import annotations

from dataclasses import dataclass

from gitcontext.models import (
    ArbiterAction,
    ArbiterDecision,
    CompressedRepresentation,
    MemoryClass,
    StreamRecord,
)
from gitcontext.providers import MemoryClassifier, MemorySummarizer
from gitcontext.tokenizer import TokenCounter


@dataclass(frozen=True)
class ArbiterOutcome:
    """Bundle containing the ArbiterDecision, stored representation, and optional milestone."""

    decision: ArbiterDecision
    representation: CompressedRepresentation
    preserved_milestone: CompressedRepresentation | None = None


class CompressionArbiter:
    """
    Evaluates every StreamRecord and records an explicit, plain-language
    ArbiterDecision. Never performs silent compression.
    """

    def __init__(
        self,
        classifier: MemoryClassifier,
        summarizer: MemorySummarizer,
        token_counter: TokenCounter,
    ) -> None:
        self._classifier = classifier
        self._summarizer = summarizer
        self._token_counter = token_counter

    def evaluate(self, record: StreamRecord) -> ArbiterOutcome:
        """Classify a record, enforce class invariants, and produce an explained decision."""
        classification = self._classifier.classify(record)
        original_tokens = self._token_counter.count_tokens(record.content)
        assigned_class = classification.memory_class

        if assigned_class == MemoryClass.VERBATIM_ANCHOR:
            # Invariant: Verbatim Anchors are NEVER summarized or altered.
            kept_text = record.content
            resulting_tokens = original_tokens
            action = ArbiterAction.KEEP
            reason = f"{classification.reason} Preserved exact original wording."
            rep = CompressedRepresentation(
                record_id=record.record_id,
                memory_class=MemoryClass.VERBATIM_ANCHOR,
                compressed_content=kept_text,
                topic=record.topic,
                token_count=resulting_tokens,
                source_content_hash=record.content_hash,
            )
            decision = ArbiterDecision(
                record_id=record.record_id,
                original_content=record.content,
                assigned_class=MemoryClass.VERBATIM_ANCHOR,
                action=action,
                reason=reason,
                original_tokens=original_tokens,
                resulting_tokens=resulting_tokens,
                topic=record.topic,
            )
            return ArbiterOutcome(decision=decision, representation=rep)

        if assigned_class == MemoryClass.DISTILLED_SUMMARY:
            summary_text = self._summarizer.summarize(record)
            resulting_tokens = self._token_counter.count_tokens(summary_text)
            action = ArbiterAction.SUMMARIZE
            reason = (
                f"{classification.reason} Condensed from {original_tokens} "
                f"to {resulting_tokens} tokens while retaining working context."
            )
            rep = CompressedRepresentation(
                record_id=record.record_id,
                memory_class=MemoryClass.DISTILLED_SUMMARY,
                compressed_content=summary_text,
                topic=record.topic,
                token_count=resulting_tokens,
                source_content_hash=record.content_hash,
            )
            decision = ArbiterDecision(
                record_id=record.record_id,
                original_content=record.content,
                assigned_class=MemoryClass.DISTILLED_SUMMARY,
                action=action,
                reason=reason,
                original_tokens=original_tokens,
                resulting_tokens=resulting_tokens,
                topic=record.topic,
            )
            return ArbiterOutcome(decision=decision, representation=rep)

        # PRUNED_EPHEMERA: preserve useful milestone info before pruning.
        milestone_text = self._summarizer.extract_milestone(record)
        preserved_milestone: CompressedRepresentation | None = None
        milestone_note = "No milestone detected."
        if milestone_text:
            milestone_tokens = self._token_counter.count_tokens(milestone_text)
            preserved_milestone = CompressedRepresentation(
                record_id=record.record_id,
                memory_class=MemoryClass.DISTILLED_SUMMARY,
                compressed_content=milestone_text,
                topic=record.topic,
                token_count=milestone_tokens,
                source_content_hash=record.content_hash,
                is_milestone_extraction=True,
            )
            milestone_note = (
                f"Preserved milestone summary ({milestone_tokens} tokens) before pruning."
            )

        rep = CompressedRepresentation(
            record_id=record.record_id,
            memory_class=MemoryClass.PRUNED_EPHEMERA,
            compressed_content="",
            topic=record.topic,
            token_count=0,
            source_content_hash=record.content_hash,
        )
        decision = ArbiterDecision(
            record_id=record.record_id,
            original_content=record.content,
            assigned_class=MemoryClass.PRUNED_EPHEMERA,
            action=ArbiterAction.DISCARD,
            reason=f"{classification.reason} {milestone_note} Marked disposable for GC.",
            original_tokens=original_tokens,
            resulting_tokens=0,
            topic=record.topic,
        )
        return ArbiterOutcome(
            decision=decision,
            representation=rep,
            preserved_milestone=preserved_milestone,
        )
