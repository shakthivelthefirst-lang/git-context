"""High-level GitContext-AI Phase 1 Memory Engine orchestrator."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from gitcontext.arbiter import ArbiterOutcome, CompressionArbiter
from gitcontext.assembler import MinimalActiveContextWindowAssembler
from gitcontext.config import GitContextConfig, configure_logging
from gitcontext.models import (
    ActiveContextPointer,
    ActiveContextWindow,
    AnchorConflict,
    AnchorIntegrityReport,
    ArbiterDecision,
    Branch,
    CompressedRepresentation,
    ContextCommit,
    ContextDiff,
    ContextNode,
    MemoryClass,
    MergeResult,
    ProviderUsageSummary,
    StreamRecord,
    TokenMetrics,
)
from gitcontext.providers import (
    ExtractiveSummarizer,
    LLMProviderAdapter,
    MemoryClassifier,
    MemorySummarizer,
    RuleBasedClassifier,
)
from gitcontext.storage import (
    PostgresStorageBackend,
    SQLiteStorageBackend,
    StorageBackend,
)
from gitcontext.tokenizer import TokenCounter, get_default_token_counter
from gitcontext.tree import HierarchicalContextTreeGenerator
from gitcontext.vcs import VersionControlEngine

logger = logging.getLogger("gitcontext.engine")


@dataclass(frozen=True)
class IngestionResult:
    """Result of ingesting one StreamRecord through the Phase 1/2 pipeline."""

    record: StreamRecord
    node: ContextNode
    outcome: ArbiterOutcome
    commit: ContextCommit | None = None


class GitContextEngine:
    """
    Phase 1 orchestrator implementing:
      Stream -> Hierarchical Context Tree -> Pruning & Summarizer ->
      Compression Arbiter -> Memory Storage & Retrieval ->
      Minimal Active Context Window Assembler.
    """

    _POSITIVE_DIRECTIVE_RE = re.compile(r"\b(always|must|require|use|enable)\s+([a-z0-9_\-\s]{3,40})", re.IGNORECASE)
    _NEGATIVE_DIRECTIVE_RE = re.compile(r"\b(never|do not|don't|forbid|prohibit|disable)\s+([a-z0-9_\-\s]{3,40})", re.IGNORECASE)

    def __init__(
        self,
        storage: StorageBackend | None = None,
        classifier: MemoryClassifier | None = None,
        summarizer: MemorySummarizer | None = None,
        token_counter: TokenCounter | None = None,
        config: GitContextConfig | None = None,
    ) -> None:
        self.config = config or GitContextConfig.from_env()
        configure_logging(self.config.log_level)

        if storage is not None:
            self.storage = storage
        elif self.config.database_url:
            self.storage = PostgresStorageBackend(self.config.database_url)
        else:
            self.storage = SQLiteStorageBackend(self.config.sqlite_path)

        self.storage.initialize()

        self._adapter = LLMProviderAdapter(
            self.config,
            fallback_classifier=RuleBasedClassifier(),
            fallback_summarizer=ExtractiveSummarizer(),
        )
        self.classifier: MemoryClassifier = classifier or self._adapter
        self.summarizer: MemorySummarizer = summarizer or self._adapter
        self.token_counter: TokenCounter = token_counter or get_default_token_counter()

        self.tree = HierarchicalContextTreeGenerator()
        self.arbiter = CompressionArbiter(
            classifier=self.classifier,
            summarizer=self.summarizer,
            token_counter=self.token_counter,
        )
        self.assembler = MinimalActiveContextWindowAssembler()
        self.vcs = VersionControlEngine(self.storage)
        self._seeded_sessions: set[str] = set()

    def _ensure_session_heads(self, session_id: str) -> None:
        if session_id not in self._seeded_sessions:
            heads = self.storage.get_topic_heads(session_id)
            for topic, node_id in heads.items():
                self.tree.seed_topic_head(topic, node_id)
            self._seeded_sessions.add(session_id)

    def ingest(
        self,
        record: StreamRecord,
        auto_commit: bool = True,
        commit_message: str = "",
    ) -> IngestionResult:
        """Process and persist a single StreamRecord and optionally create a DAG commit."""
        self._ensure_session_heads(record.session_id)
        node = self.tree.add_record(record)
        outcome = self.arbiter.evaluate(record)

        self.storage.save_ingestion(
            record=record,
            node=node,
            decision=outcome.decision,
            representation=outcome.representation,
            preserved_milestone=outcome.preserved_milestone,
        )

        created_commit: ContextCommit | None = None
        if auto_commit:
            ptr = self.vcs.get_active_pointer(record.session_id)
            parent_ids = [ptr.active_commit_id] if ptr.active_commit_id else []
            parent_commit = (
                self.storage.get_commit(ptr.active_commit_id)
                if ptr.active_commit_id
                else None
            )

            rec_ids = list(parent_commit.record_ids) if parent_commit else []
            rec_ids.append(record.record_id)

            anchor_ids = list(parent_commit.verbatim_anchor_ids) if parent_commit else []
            summary_ids = list(parent_commit.distilled_summary_ids) if parent_commit else []
            ephemera_ids = list(parent_commit.pruned_ephemera_ids) if parent_commit else []
            decision_ids = list(parent_commit.arbiter_decision_ids) if parent_commit else []
            decision_ids.append(outcome.decision.decision_id)

            rep = outcome.representation
            if rep.memory_class == MemoryClass.VERBATIM_ANCHOR:
                anchor_ids.append(rep.rep_id)
            elif rep.memory_class == MemoryClass.DISTILLED_SUMMARY:
                summary_ids.append(rep.rep_id)
            else:
                ephemera_ids.append(rep.rep_id)
                if outcome.preserved_milestone is not None:
                    summary_ids.append(outcome.preserved_milestone.rep_id)

            active_reps = self.vcs._deduplicate_reps(
                self.storage.get_representations_by_ids(anchor_ids + summary_ids)
            )
            v_tokens = sum(
                r.token_count for r in active_reps if r.memory_class == MemoryClass.VERBATIM_ANCHOR
            )
            s_tokens = sum(
                r.token_count for r in active_reps if r.memory_class == MemoryClass.DISTILLED_SUMMARY
            )
            created_commit = self.vcs.create_commit(
                session_id=record.session_id,
                topic=record.topic,
                record_ids=rec_ids,
                verbatim_anchor_ids=anchor_ids,
                distilled_summary_ids=summary_ids,
                pruned_ephemera_ids=ephemera_ids,
                arbiter_decision_ids=decision_ids,
                token_stats={
                    "retained_verbatim_tokens": v_tokens,
                    "distilled_summary_tokens": s_tokens,
                    "final_active_tokens": v_tokens + s_tokens,
                },
                parent_commit_ids=parent_ids,
                message=commit_message or f"Ingest {record.role} ({record.topic})",
                branch_name=ptr.active_branch,
            )

        logger.debug(
            "Ingested record=%s topic=%s class=%s action=%s (%d -> %d tokens)",
            record.record_id,
            record.topic,
            outcome.decision.assigned_class.value,
            outcome.decision.action.value,
            outcome.decision.original_tokens,
            outcome.decision.resulting_tokens,
        )
        return IngestionResult(
            record=record, node=node, outcome=outcome, commit=created_commit
        )

    def ingest_batch(
        self, records: list[StreamRecord], auto_commit: bool = True
    ) -> list[IngestionResult]:
        """Ingest a sequence of StreamRecords in order."""
        return [self.ingest(rec, auto_commit=auto_commit) for rec in records]

    def assemble_active_context(
        self,
        session_id: str,
        topic: str | None = None,
        max_tokens: int | None = None,
        commit_id: str | None = None,
        branch: str | None = None,
    ) -> ActiveContextWindow:
        """
        Reconstruct the minimal active context window from a specific commit,
        branch head, active session pointer, or raw session representations.
        """
        target_commit_id = commit_id
        if target_commit_id is None and branch is not None:
            br = self.storage.get_branch(session_id, branch)
            if br is None:
                raise ValueError(f"Branch '{branch}' not found in session '{session_id}'.")
            target_commit_id = br.head_commit_id
        if target_commit_id is None:
            ptr = self.storage.get_active_pointer(session_id)
            if ptr is not None:
                target_commit_id = ptr.active_commit_id

        if target_commit_id is not None:
            commit_obj = self.storage.get_commit(target_commit_id)
            if commit_obj is None:
                raise ValueError(f"Commit '{target_commit_id}' not found.")
            reps = self.storage.get_representations_by_ids(
                commit_obj.verbatim_anchor_ids + commit_obj.distilled_summary_ids
            )
            if topic is not None:
                reps = [r for r in reps if r.topic == topic]
        else:
            reps = self.storage.get_representations(session_id=session_id, topic=topic)

        return self.assembler.assemble(
            session_id=session_id,
            representations=reps,
            topic_filter=topic,
            max_tokens=max_tokens,
        )

    def retrieve_by_topic(
        self, session_id: str, topic: str
    ) -> list[CompressedRepresentation]:
        """Retrieve all non-ephemeral stored representations for a given topic."""
        reps = self.storage.get_representations(session_id=session_id, topic=topic)
        return [r for r in reps if r.memory_class != MemoryClass.PRUNED_EPHEMERA]

    def reconstruct_session(self, session_id: str) -> str:
        """Reconstruct a full working context prompt from persistent storage."""
        window = self.assemble_active_context(session_id=session_id)
        return window.render()

    def get_original_records(
        self, session_id: str, topic: str | None = None
    ) -> list[StreamRecord]:
        """Retrieve original un-compressed records (stored separately from summaries)."""
        return self.storage.get_original_records(session_id=session_id, topic=topic)

    def get_record_by_id(self, record_id: str) -> StreamRecord | None:
        """Retrieve a single historical original record by record_id."""
        return self.storage.get_record_by_id(record_id)

    def get_pruned_records(
        self, session_id: str, topic: str | None = None
    ) -> list[StreamRecord]:
        """Identify and retrieve original records that were marked PRUNED_EPHEMERA."""
        decisions = self.storage.get_arbiter_decisions(session_id=session_id, topic=topic)
        pruned_ids = {
            d.record_id
            for d in decisions
            if d.assigned_class == MemoryClass.PRUNED_EPHEMERA
        }
        originals = self.storage.get_original_records(session_id=session_id, topic=topic)
        return [rec for rec in originals if rec.record_id in pruned_ids]

    def get_arbiter_decisions(
        self, session_id: str, topic: str | None = None
    ) -> list[ArbiterDecision]:
        """Return every recorded Compression Arbiter decision for inspection."""
        return self.storage.get_arbiter_decisions(session_id=session_id, topic=topic)

    def get_context_nodes(
        self, session_id: str, topic: str | None = None
    ) -> list[ContextNode]:
        """Return hierarchical context tree nodes (with Phase 2 DAG parent hashes)."""
        return self.storage.get_context_nodes(session_id=session_id, topic=topic)

    def purge_ephemera(self, session_id: str) -> int:
        """Garbage-collect PRUNED_EPHEMERA representations while keeping audit logs."""
        deleted = self.storage.purge_ephemera(session_id=session_id)
        logger.info("Purged %d ephemeral representations for session=%s", deleted, session_id)
        return deleted

    def verify_anchor_integrity(self, session_id: str) -> AnchorIntegrityReport:
        """
        Verify exact text preservation, content hashes, duplicates, and
        conflicting instructions across all Verbatim Anchors in a session.
        """
        anchors = self.storage.get_representations(
            session_id=session_id, memory_class=MemoryClass.VERBATIM_ANCHOR
        )
        originals = {
            rec.record_id: rec
            for rec in self.storage.get_original_records(session_id=session_id)
        }

        valid_count = 0
        hash_mismatches: list[str] = []
        seen_hashes: set[str] = set()
        duplicate_count = 0

        for anchor in anchors:
            orig = originals.get(anchor.record_id)
            if orig is None:
                hash_mismatches.append(anchor.record_id)
                continue
            exact_match = anchor.compressed_content == orig.content
            hash_match = (
                not anchor.source_content_hash
                or anchor.source_content_hash == orig.content_hash
            )
            if exact_match and hash_match:
                valid_count += 1
            else:
                hash_mismatches.append(anchor.record_id)

            if orig.content_hash in seen_hashes:
                duplicate_count += 1
            else:
                seen_hashes.add(orig.content_hash)

        conflicts = self._detect_anchor_conflicts(anchors)
        return AnchorIntegrityReport(
            total_anchors=len(anchors),
            valid_anchors=valid_count,
            hash_mismatches=hash_mismatches,
            duplicate_anchors=duplicate_count,
            conflicts=conflicts,
        )

    _STOPWORDS = {"a", "an", "the", "for", "in", "on", "to", "of", "and", "or", "with", "use"}

    def _extract_directive_terms(self, pattern: re.Pattern[str], text: str) -> list[set[str]]:
        phrases: list[set[str]] = []
        for match in pattern.finditer(text):
            words = {
                w
                for w in re.findall(r"[a-z0-9_]+", match.group(2).lower())
                if len(w) > 2 and w not in self._STOPWORDS
            }
            if words:
                phrases.append(words)
        return phrases

    def _detect_anchor_conflicts(
        self, anchors: list[CompressedRepresentation]
    ) -> list[AnchorConflict]:
        # Deduplicate identical anchors so duplicate copies don't emit duplicate conflicts.
        unique_anchors: list[CompressedRepresentation] = []
        seen: set[tuple[str, str]] = set()
        for a in anchors:
            key = (a.topic, a.compressed_content)
            if key not in seen:
                seen.add(key)
                unique_anchors.append(a)

        conflicts: list[AnchorConflict] = []
        for idx, older in enumerate(unique_anchors):
            older_pos = self._extract_directive_terms(
                self._POSITIVE_DIRECTIVE_RE, older.compressed_content
            )
            older_neg = self._extract_directive_terms(
                self._NEGATIVE_DIRECTIVE_RE, older.compressed_content
            )
            for newer in unique_anchors[idx + 1 :]:
                if older.topic != newer.topic or older.record_id == newer.record_id:
                    continue
                newer_pos = self._extract_directive_terms(
                    self._POSITIVE_DIRECTIVE_RE, newer.compressed_content
                )
                newer_neg = self._extract_directive_terms(
                    self._NEGATIVE_DIRECTIVE_RE, newer.compressed_content
                )
                matched_terms: set[str] = set()
                for p in older_pos:
                    for n in newer_neg:
                        shared = p & n
                        threshold = 1 if (len(p) == 1 or len(n) == 1) else 2
                        if len(shared) >= threshold:
                            matched_terms |= shared
                for n in older_neg:
                    for p in newer_pos:
                        shared = n & p
                        threshold = 1 if (len(n) == 1 or len(p) == 1) else 2
                        if len(shared) >= threshold:
                            matched_terms |= shared
                if matched_terms:
                    conflicts.append(
                        AnchorConflict(
                            existing_record_id=older.record_id,
                            new_record_id=newer.record_id,
                            topic=older.topic,
                            existing_text=older.compressed_content,
                            new_text=newer.compressed_content,
                            reason=(
                                "Conflicting directive detected on terms: "
                                f"{', '.join(sorted(matched_terms))}"
                            ),
                        )
                    )
        return conflicts

    def get_token_metrics(
        self,
        session_id: str,
        topic: str | None = None,
        max_tokens: int | None = None,
        commit_id: str | None = None,
        branch: str | None = None,
    ) -> TokenMetrics:
        """
        Measure original, verbatim, distilled, preserved milestone, pruned,
        and active tokens without double-counting duplicate or milestone records.
        """
        decisions = self.storage.get_arbiter_decisions(session_id=session_id, topic=topic)
        active = self.assemble_active_context(
            session_id=session_id,
            topic=topic,
            max_tokens=max_tokens,
            commit_id=commit_id,
            branch=branch,
        )

        # Scope decisions to active commit if one is selected/active, else whole session.
        target_cid = commit_id
        if target_cid is None and branch is not None:
            br = self.storage.get_branch(session_id, branch)
            target_cid = br.head_commit_id if br else None
        if target_cid is None:
            ptr = self.storage.get_active_pointer(session_id)
            if ptr is not None:
                target_cid = ptr.active_commit_id
        if target_cid is not None:
            c_obj = self.storage.get_commit(target_cid)
            if c_obj is not None:
                c_dec_ids = set(c_obj.arbiter_decision_ids)
                decisions = [d for d in decisions if d.decision_id in c_dec_ids]

        original_tokens = sum(d.original_tokens for d in decisions)
        retained_verbatim_tokens = sum(
            r.token_count for r in active.verbatim_anchors
        )
        distilled_summary_tokens = sum(
            r.token_count
            for r in active.distilled_summaries
            if not r.is_milestone_extraction
        )
        preserved_milestone_tokens = sum(
            r.token_count
            for r in active.distilled_summaries
            if r.is_milestone_extraction
        )
        pruned_tokens = sum(
            d.original_tokens
            for d in decisions
            if d.assigned_class == MemoryClass.PRUNED_EPHEMERA
        )
        final_active_tokens = active.total_tokens

        if original_tokens > 0:
            reduction_pct = round(
                ((original_tokens - final_active_tokens) / original_tokens) * 100.0, 2
            )
        else:
            reduction_pct = 0.0

        provider_usage: ProviderUsageSummary | None = None
        if self._adapter.usage_history:
            p_tok = sum(u.prompt_tokens or 0 for u in self._adapter.usage_history)
            c_tok = sum(u.completion_tokens or 0 for u in self._adapter.usage_history)
            t_tok = sum(u.total_tokens or 0 for u in self._adapter.usage_history)
            calls = sum(1 for u in self._adapter.usage_history if u.total_tokens is not None)
            provider_usage = ProviderUsageSummary(
                prompt_tokens=p_tok,
                completion_tokens=c_tok,
                total_tokens=t_tok,
                calls_with_usage=calls,
            )

        return TokenMetrics(
            original_tokens=original_tokens,
            retained_verbatim_tokens=retained_verbatim_tokens,
            distilled_summary_tokens=distilled_summary_tokens,
            pruned_tokens=pruned_tokens,
            final_active_tokens=final_active_tokens,
            reduction_percentage=reduction_pct,
            preserved_milestone_tokens=preserved_milestone_tokens,
            counting_method=getattr(self.token_counter, "counting_method", "estimated"),
            provider_usage=provider_usage,
        )

    def close(self) -> None:
        """Close underlying storage resources."""
        self.storage.close()

    # --- Phase 2: Git-Style Version Control API ---

    def create_branch(
        self, session_id: str, branch_name: str, from_commit_id: str | None = None
    ) -> Branch:
        return self.vcs.create_branch(session_id, branch_name, from_commit_id=from_commit_id)

    def switch_branch(self, session_id: str, branch_name: str) -> ActiveContextPointer:
        return self.vcs.switch_branch(session_id, branch_name)

    def list_branches(self, session_id: str) -> list[Branch]:
        return self.vcs.list_branches(session_id)

    def get_active_pointer(self, session_id: str) -> ActiveContextPointer:
        return self.vcs.get_active_pointer(session_id)

    def get_commit(self, commit_id: str) -> ContextCommit | None:
        return self.storage.get_commit(commit_id)

    def list_commits(self, session_id: str) -> list[ContextCommit]:
        return self.storage.list_commits(session_id)

    def diff_commits(self, base_commit_id: str, target_commit_id: str) -> ContextDiff:
        return self.vcs.diff_commits(base_commit_id, target_commit_id)

    def diff_branches(
        self, session_id: str, base_branch: str, target_branch: str
    ) -> ContextDiff:
        return self.vcs.diff_branches(session_id, base_branch, target_branch)

    def merge_branches(
        self,
        session_id: str,
        source_branch: str,
        target_branch: str,
        resolutions: dict[str, str] | None = None,
        message: str = "",
        allow_unrelated: bool = False,
    ) -> MergeResult:
        return self.vcs.merge_branches(
            session_id,
            source_branch,
            target_branch,
            resolutions=resolutions,
            message=message,
            allow_unrelated=allow_unrelated,
        )

    def rollback(self, session_id: str, target_commit_id: str) -> ActiveContextPointer:
        return self.vcs.rollback(session_id, target_commit_id)

    def restart_from_commit(
        self, session_id: str, commit_id: str, new_branch_name: str | None = None
    ) -> ActiveContextPointer:
        return self.vcs.restart_from_commit(
            session_id, commit_id, new_branch_name=new_branch_name
        )

    def reconstruct_at_commit(
        self,
        session_id: str,
        commit_id: str,
        topic: str | None = None,
        max_tokens: int | None = None,
    ) -> str:
        window = self.assemble_active_context(
            session_id=session_id,
            topic=topic,
            max_tokens=max_tokens,
            commit_id=commit_id,
        )
        return window.render()

    def validate_dag(self, session_id: str, force_full: bool = False) -> bool:
        return self.vcs.validate_dag(session_id, force_full=force_full)
