"""Pure-Python data adapter for the Stage 3C Memory Inspector."""

from __future__ import annotations

from dataclasses import dataclass

from gitcontext.engine import GitContextEngine
from gitcontext.models import (
    ArbiterAction,
    CompressedRepresentation,
    ContextCommit,
    ContextDiff,
    MemoryClass,
)


@dataclass(frozen=True)
class AnchorItem:
    rep_id: str
    record_id: str
    content: str
    topic: str
    commit_id: str
    timestamp: str
    preservation_reason: str
    token_count: int
    integrity_status: str  # VERIFIED | UNVERIFIED | MISSING_SOURCE


@dataclass(frozen=True)
class SummaryItem:
    rep_id: str
    record_id: str
    compressed_content: str
    original_content: str | None
    topic: str
    commit_id: str
    timestamp: str
    token_count: int
    is_milestone_extraction: bool
    source_content_hash: str


@dataclass(frozen=True)
class EphemeraItem:
    rep_id: str
    record_id: str
    topic: str
    pruning_reason: str
    original_tokens: int
    commit_id: str
    timestamp: str
    storage_status: str  # MARKED_FOR_GC | PURGED_FROM_ACTIVE_MEMORY | PERMANENTLY_PURGED


@dataclass(frozen=True)
class ArbiterItem:
    decision_id: str
    record_id: str
    action: ArbiterAction
    assigned_class: MemoryClass
    original_content: str
    reason: str
    original_tokens: int
    resulting_tokens: int
    topic: str
    timestamp: str
    commit_id: str
    representation_content: str | None


@dataclass(frozen=True)
class MemorySnapshot:
    session_id: str
    active_branch: str
    active_head_id: str | None
    commits: list[ContextCommit]
    topics: list[str]
    anchors: list[AnchorItem]
    summaries: list[SummaryItem]
    ephemera: list[EphemeraItem]
    decisions: list[ArbiterItem]


@dataclass(frozen=True)
class ReconstructedContextView:
    commit: ContextCommit
    is_current_head: bool
    anchors: list[CompressedRepresentation]
    summaries: list[CompressedRepresentation]
    excluded_ephemera_ids: list[str]
    total_active_tokens: int
    status: str


def build_memory_snapshot(engine: GitContextEngine, session_id: str) -> MemorySnapshot:
    """Build a read-only MemorySnapshot from actual backend records."""
    commits = engine.list_commits(session_id)
    ptr = engine.storage.get_active_pointer(session_id)
    active_branch = ptr.active_branch if ptr else "main"
    active_head_id = ptr.active_commit_id if ptr else None

    originals = {
        r.record_id: r for r in engine.get_original_records(session_id)
    }
    reps = engine.storage.get_representations(session_id)
    decisions = engine.get_arbiter_decisions(session_id)
    integrity = engine.verify_anchor_integrity(session_id)
    mismatch_ids = set(integrity.hash_mismatches)

    # Map record_id / rep_id / decision_id -> earliest introducing commit_id
    record_commit: dict[str, str] = {}
    rep_commit: dict[str, str] = {}
    decision_commit: dict[str, str] = {}
    for c in commits:
        for rid in c.record_ids:
            record_commit.setdefault(rid, c.commit_id)
        for rep_id in c.verbatim_anchor_ids + c.distilled_summary_ids + c.pruned_ephemera_ids:
            rep_commit.setdefault(rep_id, c.commit_id)
        for did in c.arbiter_decision_ids:
            decision_commit.setdefault(did, c.commit_id)

    decisions_by_record = {d.record_id: d for d in decisions}
    reps_by_record: dict[str, list[CompressedRepresentation]] = {}
    for rep in reps:
        reps_by_record.setdefault(rep.record_id, []).append(rep)

    anchor_items: list[AnchorItem] = []
    summary_items: list[SummaryItem] = []
    ephemera_items: list[EphemeraItem] = []

    for rep in reps:
        dec = decisions_by_record.get(rep.record_id)
        orig = originals.get(rep.record_id)
        cid = rep_commit.get(rep.rep_id) or record_commit.get(rep.record_id, "Uncommitted")

        if rep.memory_class == MemoryClass.VERBATIM_ANCHOR:
            if orig is None:
                status = "MISSING_SOURCE"
            elif rep.record_id in mismatch_ids or rep.compressed_content != orig.content:
                status = "UNVERIFIED"
            else:
                status = "VERIFIED"

            anchor_items.append(
                AnchorItem(
                    rep_id=rep.rep_id,
                    record_id=rep.record_id,
                    content=rep.compressed_content,
                    topic=rep.topic,
                    commit_id=cid,
                    timestamp=orig.timestamp if orig else rep.created_at,
                    preservation_reason=dec.reason if dec else "Not available",
                    token_count=rep.token_count,
                    integrity_status=status,
                )
            )
        elif rep.memory_class == MemoryClass.DISTILLED_SUMMARY:
            summary_items.append(
                SummaryItem(
                    rep_id=rep.rep_id,
                    record_id=rep.record_id,
                    compressed_content=rep.compressed_content,
                    original_content=orig.content if orig else None,
                    topic=rep.topic,
                    commit_id=cid,
                    timestamp=orig.timestamp if orig else rep.created_at,
                    token_count=rep.token_count,
                    is_milestone_extraction=rep.is_milestone_extraction,
                    source_content_hash=rep.source_content_hash,
                )
            )

    # Pruned ephemera: check both active representations (MARKED_FOR_GC) and
    # DISCARD arbiter decisions whose representation was purged (PURGED_FROM_ACTIVE_MEMORY).
    ephemera_reps_by_rec = {
        r.record_id: r for r in reps if r.memory_class == MemoryClass.PRUNED_EPHEMERA
    }
    for dec in decisions:
        if dec.assigned_class != MemoryClass.PRUNED_EPHEMERA:
            continue
        rep = ephemera_reps_by_rec.get(dec.record_id)
        orig = originals.get(dec.record_id)
        cid = (
            (rep_commit.get(rep.rep_id) if rep else None)
            or decision_commit.get(dec.decision_id)
            or record_commit.get(dec.record_id, "Uncommitted")
        )
        if rep is not None:
            storage_status = "MARKED_FOR_GC"
        elif orig is not None:
            storage_status = "PURGED_FROM_ACTIVE_MEMORY"
        else:
            storage_status = "PERMANENTLY_PURGED"

        ephemera_items.append(
            EphemeraItem(
                rep_id=rep.rep_id if rep else "purged",
                record_id=dec.record_id,
                topic=dec.topic,
                pruning_reason=dec.reason,
                original_tokens=dec.original_tokens,
                commit_id=cid,
                timestamp=dec.timestamp,
                storage_status=storage_status,
            )
        )

    arbiter_items: list[ArbiterItem] = []
    for dec in decisions:
        rec_reps = reps_by_record.get(dec.record_id, [])
        rep_text = (
            "\n".join(r.compressed_content for r in rec_reps if r.compressed_content)
            if rec_reps
            else None
        )
        cid = decision_commit.get(dec.decision_id) or record_commit.get(
            dec.record_id, "Uncommitted"
        )
        arbiter_items.append(
            ArbiterItem(
                decision_id=dec.decision_id,
                record_id=dec.record_id,
                action=dec.action,
                assigned_class=dec.assigned_class,
                original_content=dec.original_content,
                reason=dec.reason,
                original_tokens=dec.original_tokens,
                resulting_tokens=dec.resulting_tokens,
                topic=dec.topic,
                timestamp=dec.timestamp,
                commit_id=cid,
                representation_content=rep_text,
            )
        )

    topics = sorted(
        {a.topic for a in anchor_items}
        | {s.topic for s in summary_items}
        | {e.topic for e in ephemera_items}
        | {d.topic for d in arbiter_items}
    )

    return MemorySnapshot(
        session_id=session_id,
        active_branch=active_branch,
        active_head_id=active_head_id,
        commits=commits,
        topics=topics,
        anchors=anchor_items,
        summaries=summary_items,
        ephemera=ephemera_items,
        decisions=arbiter_items,
    )


def reconstruct_commit_context(
    engine: GitContextEngine, session_id: str, commit_id: str
) -> ReconstructedContextView:
    """Reconstruct historical context at commit_id without mutating active pointers."""
    commit_obj = engine.get_commit(commit_id)
    if commit_obj is None or commit_obj.session_id != session_id:
        raise ValueError(f"Commit '{commit_id}' not found in session '{session_id}'.")

    ptr = engine.storage.get_active_pointer(session_id)
    is_head = ptr is not None and ptr.active_commit_id == commit_id
    window = engine.assemble_active_context(session_id, commit_id=commit_id)
    return ReconstructedContextView(
        commit=commit_obj,
        is_current_head=is_head,
        anchors=window.verbatim_anchors,
        summaries=window.distilled_summaries,
        excluded_ephemera_ids=list(commit_obj.pruned_ephemera_ids),
        total_active_tokens=window.total_tokens,
        status="RECONSTRUCTED_OK",
    )


def compare_commits_safe(
    engine: GitContextEngine, base_commit_id: str, target_commit_id: str
) -> tuple[ContextDiff | None, str | None]:
    """Compare two commits via engine.diff_commits(), returning (diff, error_message)."""
    try:
        return engine.diff_commits(base_commit_id, target_commit_id), None
    except Exception as exc:
        return None, str(exc)


def filter_items(
    items: list,
    query: str = "",
    topic: str = "All",
    commit_id: str = "All",
    action: str = "All",
) -> list:
    """Filter memory or arbiter items by search text/record_id, topic, commit, and action."""
    q = query.strip().lower()
    out = []
    for item in items:
        if topic != "All" and getattr(item, "topic", None) != topic:
            continue
        if commit_id != "All" and getattr(item, "commit_id", None) != commit_id:
            continue
        if action != "All":
            item_action = getattr(item, "action", None)
            if item_action is None or item_action.value != action:
                continue
        if q:
            haystack = " ".join(
                str(getattr(item, attr, "") or "")
                for attr in (
                    "record_id",
                    "content",
                    "compressed_content",
                    "original_content",
                    "reason",
                    "pruning_reason",
                    "preservation_reason",
                    "topic",
                )
            ).lower()
            if q not in haystack:
                continue
        out.append(item)
    return out
