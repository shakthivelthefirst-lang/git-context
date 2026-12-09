"""Git-Style Semantic DAG Version Control Engine (Phase 2)."""

from __future__ import annotations

import logging
import re
from collections import OrderedDict, deque
from typing import Any

from gitcontext.models import (
    ActiveContextPointer,
    Branch,
    CompressedRepresentation,
    ContextCommit,
    ContextDiff,
    MemoryClass,
    MergeConflict,
    MergeResult,
    compute_sha256,
    utc_now_iso,
)
from gitcontext.storage.base import StorageBackend

logger = logging.getLogger("gitcontext.vcs")


class DAGValidationError(ValueError):
    """Raised when a commit, parent link, or DAG invariant is violated."""


class VersionControlEngine:
    """
    Implements Git-style Commit, Branch, Diff, Merge, Rollback, and DAG
    integrity over the persistent StorageBackend.
    """

    _POS_RE = re.compile(r"\b(always|must|require|use|enable)\s+([a-z0-9_\-\s]{3,40})", re.IGNORECASE)
    _NEG_RE = re.compile(r"\b(never|do not|don't|forbid|prohibit|disable)\s+([a-z0-9_\-\s]{3,40})", re.IGNORECASE)
    _STOPWORDS = {"a", "an", "the", "for", "in", "on", "to", "of", "and", "or", "with", "use"}

    def __init__(self, storage: StorageBackend) -> None:
        self._storage = storage
        self._validated_dag_cache: OrderedDict[tuple[str, int, str | None], bool] = OrderedDict()

    # ------------------------------------------------------------------
    # 2A: Commit Engine & DAG Integrity
    # ------------------------------------------------------------------

    def create_commit(
        self,
        session_id: str,
        topic: str,
        record_ids: list[str],
        verbatim_anchor_ids: list[str],
        distilled_summary_ids: list[str],
        pruned_ephemera_ids: list[str],
        arbiter_decision_ids: list[str],
        token_stats: dict[str, int | float],
        parent_commit_ids: list[str] | None = None,
        message: str = "",
        is_merge: bool = False,
        merge_metadata: dict[str, Any] | None = None,
        branch_name: str | None = None,
    ) -> ContextCommit:
        """Create an immutable, SHA-256 content-addressed commit and advance branch head."""
        parents = list(parent_commit_ids or [])
        for pid in parents:
            parent = self._storage.get_commit(pid)
            if parent is None:
                raise DAGValidationError(f"Parent commit '{pid}' does not exist.")
            if parent.session_id != session_id:
                raise DAGValidationError(
                    f"Parent commit '{pid}' belongs to a different session."
                )

        if is_merge and len(parents) != 2:
            raise DAGValidationError("Merge commits must reference exactly two parents.")

        ts = utc_now_iso()
        meta = dict(merge_metadata or {})
        commit_id = ContextCommit.compute_commit_id(
            parent_commit_ids=parents,
            timestamp=ts,
            topic=topic,
            session_id=session_id,
            record_ids=record_ids,
            verbatim_anchor_ids=verbatim_anchor_ids,
            distilled_summary_ids=distilled_summary_ids,
            pruned_ephemera_ids=pruned_ephemera_ids,
            arbiter_decision_ids=arbiter_decision_ids,
            token_stats=token_stats,
            message=message,
            is_merge=is_merge,
            merge_metadata=meta,
        )

        if self._storage.get_commit(commit_id) is not None:
            raise DAGValidationError(
                f"Immutable commit '{commit_id}' already exists; cannot overwrite."
            )
        if commit_id in parents:
            raise DAGValidationError("Self-referential parent commit cycle detected.")

        commit = ContextCommit(
            commit_id=commit_id,
            parent_commit_ids=parents,
            timestamp=ts,
            topic=topic,
            session_id=session_id,
            record_ids=list(record_ids),
            verbatim_anchor_ids=list(verbatim_anchor_ids),
            distilled_summary_ids=list(distilled_summary_ids),
            pruned_ephemera_ids=list(pruned_ephemera_ids),
            arbiter_decision_ids=list(arbiter_decision_ids),
            token_stats=dict(token_stats),
            message=message,
            is_merge=is_merge,
            merge_metadata=meta,
        )
        if branch_name is not None:
            existing_branch = self._storage.get_branch(session_id, branch_name)
            created_at = existing_branch.created_at if existing_branch else ts
            created_from = existing_branch.created_from_commit_id if existing_branch else None
            branch_obj = Branch(
                session_id=session_id,
                name=branch_name,
                head_commit_id=commit.commit_id,
                created_at=created_at,
                created_from_commit_id=created_from,
            )
            ptr_obj = ActiveContextPointer(
                session_id=session_id,
                active_branch=branch_name,
                active_commit_id=commit.commit_id,
            )
            self._storage.save_commit_atomic(commit, branch=branch_obj, pointer=ptr_obj)
        else:
            self._storage.save_commit_atomic(commit)

        logger.debug("Created commit %s (parents=%s)", commit.commit_id[:12], parents)
        return commit

    def validate_dag(self, session_id: str, force_full: bool = False) -> bool:
        """
        Verify SHA-256 hashes, parent existence, merge ancestry, and acyclicity
        for all commits in a session. Uses a bounded cache keyed by
        (session_id, commit_count, latest_commit_id) unless force_full=True.
        """
        commits = self._storage.list_commits(session_id)
        last_cid = commits[-1].commit_id if commits else None
        cache_key = (session_id, len(commits), last_cid)
        if not force_full and cache_key in self._validated_dag_cache:
            self._validated_dag_cache.move_to_end(cache_key)
            return True

        by_id = {c.commit_id: c for c in commits}

        for c in commits:
            if not c.verify_hash():
                raise DAGValidationError(f"Commit {c.commit_id} failed SHA-256 verification.")
            for pid in c.parent_commit_ids:
                if pid not in by_id:
                    raise DAGValidationError(
                        f"Commit {c.commit_id} references missing parent {pid}."
                    )
            if c.is_merge and len(c.parent_commit_ids) != 2:
                raise DAGValidationError(
                    f"Merge commit {c.commit_id} must have 2 parents."
                )
            if not c.is_merge and len(c.parent_commit_ids) > 1:
                raise DAGValidationError(
                    f"Non-merge commit {c.commit_id} cannot have multiple parents."
                )

        # Iterative 3-color cycle detection (0=unvisited, 1=visiting, 2=visited)
        state: dict[str, int] = {}
        for start_cid in by_id:
            if state.get(start_cid, 0) != 0:
                continue
            stack: list[tuple[str, bool]] = [(start_cid, False)]
            while stack:
                cid, exiting = stack.pop()
                if exiting:
                    state[cid] = 2
                    continue
                st = state.get(cid, 0)
                if st == 2:
                    continue
                if st == 1:
                    raise DAGValidationError(f"Cycle detected in DAG at commit {cid}.")
                state[cid] = 1
                stack.append((cid, True))
                for pid in by_id[cid].parent_commit_ids:
                    p_st = state.get(pid, 0)
                    if p_st == 1:
                        raise DAGValidationError(f"Cycle detected in DAG at commit {pid}.")
                    if p_st == 0:
                        stack.append((pid, False))

        self._validated_dag_cache[cache_key] = True
        self._validated_dag_cache.move_to_end(cache_key)
        if len(self._validated_dag_cache) > 256:
            self._validated_dag_cache.popitem(last=False)
        return True

    # ------------------------------------------------------------------
    # 2B: Branch Engine & Rollback / Restart
    # ------------------------------------------------------------------

    def ensure_main_branch(self, session_id: str) -> Branch:
        """Ensure 'main' branch and active pointer exist for a session."""
        main = self._storage.get_branch(session_id, "main")
        if main is None:
            main = Branch(session_id=session_id, name="main", head_commit_id=None)
            self._storage.save_branch(main)
        if self._storage.get_active_pointer(session_id) is None:
            self._storage.set_active_pointer(
                ActiveContextPointer(
                    session_id=session_id,
                    active_branch="main",
                    active_commit_id=main.head_commit_id,
                )
            )
        return main

    def create_branch(
        self,
        session_id: str,
        branch_name: str,
        from_commit_id: str | None = None,
    ) -> Branch:
        """Create a new branch from a historical commit or current active commit."""
        if not branch_name or not branch_name.strip():
            raise ValueError("branch_name must be non-empty")
        if self._storage.get_branch(session_id, branch_name) is not None:
            raise DAGValidationError(f"Branch '{branch_name}' already exists.")

        self.ensure_main_branch(session_id)
        if from_commit_id is None:
            ptr = self._storage.get_active_pointer(session_id)
            from_commit_id = ptr.active_commit_id if ptr else None

        if from_commit_id is not None:
            target = self._storage.get_commit(from_commit_id)
            if target is None or target.session_id != session_id:
                raise DAGValidationError(
                    f"Cannot branch from unknown commit '{from_commit_id}'."
                )

        branch = Branch(
            session_id=session_id,
            name=branch_name,
            head_commit_id=from_commit_id,
            created_from_commit_id=from_commit_id,
        )
        self._storage.save_branch(branch)
        return branch

    def switch_branch(self, session_id: str, branch_name: str) -> ActiveContextPointer:
        """Switch the active context pointer to an existing branch."""
        branch = self._storage.get_branch(session_id, branch_name)
        if branch is None:
            raise DAGValidationError(f"Branch '{branch_name}' does not exist.")
        ptr = ActiveContextPointer(
            session_id=session_id,
            active_branch=branch.name,
            active_commit_id=branch.head_commit_id,
        )
        self._storage.set_active_pointer(ptr)
        return ptr

    def get_active_pointer(self, session_id: str) -> ActiveContextPointer:
        self.ensure_main_branch(session_id)
        ptr = self._storage.get_active_pointer(session_id)
        assert ptr is not None
        return ptr

    def list_branches(self, session_id: str) -> list[Branch]:
        self.ensure_main_branch(session_id)
        return self._storage.list_branches(session_id)

    def get_commit_history(self, commit_id: str | None) -> list[ContextCommit]:
        """Return commits reachable from commit_id in topological (oldest-first) order."""
        if not commit_id:
            return []
        loaded: dict[str, ContextCommit] = {}
        order: list[ContextCommit] = []
        stack: list[tuple[str, bool]] = [(commit_id, False)]

        while stack:
            cid, exiting = stack.pop()
            if exiting:
                order.append(loaded[cid])
                continue
            if cid in loaded:
                continue
            c = self._storage.get_commit(cid)
            if c is None:
                raise DAGValidationError(f"Missing commit '{cid}' in ancestry.")
            loaded[cid] = c
            stack.append((cid, True))
            for pid in reversed(c.parent_commit_ids):
                if pid not in loaded:
                    stack.append((pid, False))

        return order

    def rollback(self, session_id: str, target_commit_id: str) -> ActiveContextPointer:
        """
        One-click rollback: move active context pointer to a historical commit
        without deleting newer commits.
        """
        target = self._storage.get_commit(target_commit_id)
        if target is None or target.session_id != session_id:
            raise DAGValidationError(
                f"Target commit '{target_commit_id}' not found in session '{session_id}'."
            )
        current = self.get_active_pointer(session_id)
        ptr = ActiveContextPointer(
            session_id=session_id,
            active_branch=current.active_branch,
            active_commit_id=target_commit_id,
        )
        self._storage.set_active_pointer(ptr)
        return ptr

    def restart_from_commit(
        self,
        session_id: str,
        commit_id: str,
        new_branch_name: str | None = None,
    ) -> ActiveContextPointer:
        """Restart execution from an earlier commit (on a new branch or rolled-back pointer)."""
        if new_branch_name:
            self.create_branch(session_id, new_branch_name, from_commit_id=commit_id)
            return self.switch_branch(session_id, new_branch_name)
        return self.rollback(session_id, commit_id)

    # ------------------------------------------------------------------
    # 2C: Diff Engine & Non-Destructive Merge Engine
    # ------------------------------------------------------------------

    def diff_commits(self, base_commit_id: str, target_commit_id: str) -> ContextDiff:
        """Compare any two commits across records, anchors, summaries, decisions, and tokens."""
        base_c = self._storage.get_commit(base_commit_id)
        target_c = self._storage.get_commit(target_commit_id)
        if base_c is None or target_c is None:
            raise DAGValidationError("Both commits must exist to compute a diff.")

        base_records = set(base_c.record_ids)
        target_records = set(target_c.record_ids)

        base_rep_ids = base_c.verbatim_anchor_ids + base_c.distilled_summary_ids
        target_rep_ids = target_c.verbatim_anchor_ids + target_c.distilled_summary_ids
        base_reps = {
            r.record_id: r for r in self._storage.get_representations_by_ids(base_rep_ids)
        }
        target_reps = {
            r.record_id: r for r in self._storage.get_representations_by_ids(target_rep_ids)
        }

        modified_summaries: list[dict[str, str]] = []
        classification_changes: list[dict[str, str]] = []
        for rid in sorted(base_records & target_records):
            br = base_reps.get(rid)
            tr = target_reps.get(rid)
            if br and tr:
                if br.memory_class != tr.memory_class:
                    classification_changes.append(
                        {
                            "record_id": rid,
                            "from_class": br.memory_class.value,
                            "to_class": tr.memory_class.value,
                        }
                    )
                if (
                    br.memory_class == MemoryClass.DISTILLED_SUMMARY
                    and tr.memory_class == MemoryClass.DISTILLED_SUMMARY
                    and br.compressed_content != tr.compressed_content
                ):
                    modified_summaries.append(
                        {
                            "record_id": rid,
                            "from_summary": br.compressed_content,
                            "to_summary": tr.compressed_content,
                        }
                    )

        base_anchor_texts = {
            r.compressed_content
            for r in self._storage.get_representations_by_ids(base_c.verbatim_anchor_ids)
        }
        target_anchor_texts = {
            r.compressed_content
            for r in self._storage.get_representations_by_ids(target_c.verbatim_anchor_ids)
        }

        base_dec_set = set(base_c.arbiter_decision_ids)
        target_dec_set = set(target_c.arbiter_decision_ids)
        decision_changes = [
            {"decision_id": d, "change": "added"}
            for d in sorted(target_dec_set - base_dec_set)
        ] + [
            {"decision_id": d, "change": "removed"}
            for d in sorted(base_dec_set - target_dec_set)
        ]

        token_delta: dict[str, int | float] = {}
        all_keys = set(base_c.token_stats.keys()) | set(target_c.token_stats.keys())
        for k in sorted(all_keys):
            v1 = base_c.token_stats.get(k, 0)
            v2 = target_c.token_stats.get(k, 0)
            if isinstance(v1, (int, float)) and isinstance(v2, (int, float)):
                token_delta[k] = round(v2 - v1, 2) if isinstance(v1, float) or isinstance(v2, float) else (v2 - v1)

        return ContextDiff(
            base_ref=base_commit_id,
            target_ref=target_commit_id,
            added_record_ids=sorted(target_records - base_records),
            removed_record_ids=sorted(base_records - target_records),
            modified_summaries=modified_summaries,
            anchor_changes={
                "added": sorted(target_anchor_texts - base_anchor_texts),
                "removed": sorted(base_anchor_texts - target_anchor_texts),
            },
            classification_changes=classification_changes,
            decision_changes=decision_changes,
            token_delta=token_delta,
        )

    def diff_branches(
        self, session_id: str, base_branch: str, target_branch: str
    ) -> ContextDiff:
        """Compare the head commits of two branches."""
        b1 = self._storage.get_branch(session_id, base_branch)
        b2 = self._storage.get_branch(session_id, target_branch)
        if b1 is None or b2 is None:
            raise DAGValidationError("Both branches must exist to compute a diff.")
        if not b1.head_commit_id or not b2.head_commit_id:
            raise DAGValidationError("Both branches must have at least one commit.")
        return self.diff_commits(b1.head_commit_id, b2.head_commit_id)

    def find_common_ancestor(
        self, commit_a_id: str, commit_b_id: str
    ) -> str | None:
        """Find the nearest common ancestor (LCA) of two commits in the DAG."""
        ancestors_a: set[str] = set()
        stack_a = [commit_a_id]
        while stack_a:
            cid = stack_a.pop()
            if cid in ancestors_a:
                continue
            c = self._storage.get_commit(cid)
            if c is None:
                raise DAGValidationError(f"Missing commit '{cid}' in ancestry.")
            ancestors_a.add(cid)
            stack_a.extend(c.parent_commit_ids)

        queue = deque([commit_b_id])
        seen: set[str] = set()
        while queue:
            cid = queue.popleft()
            if cid in seen:
                continue
            seen.add(cid)
            if cid in ancestors_a:
                return cid
            c = self._storage.get_commit(cid)
            if c:
                queue.extend(c.parent_commit_ids)
        return None

    def merge_branches(
        self,
        session_id: str,
        source_branch: str,
        target_branch: str,
        resolutions: dict[str, str] | None = None,
        message: str = "",
        allow_unrelated: bool = False,
    ) -> MergeResult:
        """
        Non-destructively merge source_branch into target_branch.
        Preserves all Verbatim Anchors and both branch histories.
        Never silently resolves conflicting permanent instructions.
        """
        if source_branch == target_branch:
            raise DAGValidationError("Cannot merge a branch into itself.")
        src = self._storage.get_branch(session_id, source_branch)
        tgt = self._storage.get_branch(session_id, target_branch)
        if src is None or tgt is None:
            raise DAGValidationError("Both source and target branches must exist.")
        if not src.head_commit_id or not tgt.head_commit_id:
            raise DAGValidationError("Both branches must have commits before merging.")

        lca_id = self.find_common_ancestor(src.head_commit_id, tgt.head_commit_id)
        if lca_id is None and not allow_unrelated:
            raise DAGValidationError(
                f"Branches '{source_branch}' and '{target_branch}' share no common ancestor."
            )
        src_commit = self._storage.get_commit(src.head_commit_id)
        tgt_commit = self._storage.get_commit(tgt.head_commit_id)
        assert src_commit is not None and tgt_commit is not None

        src_anchors = self._storage.get_representations_by_ids(src_commit.verbatim_anchor_ids)
        tgt_anchors = self._storage.get_representations_by_ids(tgt_commit.verbatim_anchor_ids)
        src_summaries = self._storage.get_representations_by_ids(src_commit.distilled_summary_ids)
        tgt_summaries = self._storage.get_representations_by_ids(tgt_commit.distilled_summary_ids)

        conflicts = self._detect_merge_conflicts(
            src_anchors, tgt_anchors, src_summaries, tgt_summaries
        )
        resolutions = resolutions or {}
        for cid, val in resolutions.items():
            if not isinstance(val, str) or not val.strip():
                raise DAGValidationError(
                    f"Resolution for conflict '{cid}' must be a non-empty string."
                )
        unresolved = [c for c in conflicts if c.conflict_id not in resolutions]

        preserved_anchor_ids = list(
            dict.fromkeys(tgt_commit.verbatim_anchor_ids + src_commit.verbatim_anchor_ids)
        )

        if unresolved:
            return MergeResult(
                merged=False,
                source_branch=source_branch,
                target_branch=target_branch,
                common_ancestor_id=lca_id,
                merge_commit=None,
                conflicts=unresolved,
                preserved_anchor_ids=preserved_anchor_ids,
            )

        merged_records = list(dict.fromkeys(tgt_commit.record_ids + src_commit.record_ids))
        merged_summaries = list(
            dict.fromkeys(tgt_commit.distilled_summary_ids + src_commit.distilled_summary_ids)
        )
        merged_ephemera = list(
            dict.fromkeys(tgt_commit.pruned_ephemera_ids + src_commit.pruned_ephemera_ids)
        )
        merged_decisions = list(
            dict.fromkeys(tgt_commit.arbiter_decision_ids + src_commit.arbiter_decision_ids)
        )

        all_reps = self._deduplicate_reps(
            self._storage.get_representations_by_ids(
                preserved_anchor_ids + merged_summaries
            )
        )
        active_tokens = sum(r.token_count for r in all_reps)
        verbatim_tokens = sum(
            r.token_count for r in all_reps if r.memory_class == MemoryClass.VERBATIM_ANCHOR
        )
        summary_tokens = sum(
            r.token_count for r in all_reps if r.memory_class == MemoryClass.DISTILLED_SUMMARY
        )

        merge_commit = self.create_commit(
            session_id=session_id,
            topic=f"merge:{source_branch}->{target_branch}",
            record_ids=merged_records,
            verbatim_anchor_ids=preserved_anchor_ids,
            distilled_summary_ids=merged_summaries,
            pruned_ephemera_ids=merged_ephemera,
            arbiter_decision_ids=merged_decisions,
            token_stats={
                "retained_verbatim_tokens": verbatim_tokens,
                "distilled_summary_tokens": summary_tokens,
                "final_active_tokens": active_tokens,
            },
            parent_commit_ids=[tgt_commit.commit_id, src_commit.commit_id],
            message=message or f"Merge branch '{source_branch}' into '{target_branch}'",
            is_merge=True,
            merge_metadata={
                "source_branch": source_branch,
                "target_branch": target_branch,
                "common_ancestor_id": lca_id,
                "resolutions": resolutions,
            },
            branch_name=target_branch,
        )

        return MergeResult(
            merged=True,
            source_branch=source_branch,
            target_branch=target_branch,
            common_ancestor_id=lca_id,
            merge_commit=merge_commit,
            conflicts=[],
            preserved_anchor_ids=preserved_anchor_ids,
        )

    def _detect_merge_conflicts(
        self,
        src_anchors: list[CompressedRepresentation],
        tgt_anchors: list[CompressedRepresentation],
        src_summaries: list[CompressedRepresentation],
        tgt_summaries: list[CompressedRepresentation],
    ) -> list[MergeConflict]:
        conflicts: list[MergeConflict] = []

        # 1. Anchor conflicts (opposing directives on same topic)
        for sa in src_anchors:
            s_pos = self._terms(self._POS_RE, sa.compressed_content)
            s_neg = self._terms(self._NEG_RE, sa.compressed_content)
            for ta in tgt_anchors:
                if sa.topic != ta.topic or sa.compressed_content == ta.compressed_content:
                    continue
                t_pos = self._terms(self._POS_RE, ta.compressed_content)
                t_neg = self._terms(self._NEG_RE, ta.compressed_content)
                overlap = self._has_term_overlap(s_pos, t_neg) | self._has_term_overlap(s_neg, t_pos)
                if overlap:
                    cid = compute_sha256(f"anchor:{sa.topic}:{sa.compressed_content}:{ta.compressed_content}")[:16]
                    conflicts.append(
                        MergeConflict(
                            conflict_id=cid,
                            conflict_type="anchor_conflict",
                            topic=sa.topic,
                            source_value=sa.compressed_content,
                            target_value=ta.compressed_content,
                            reason=f"Conflicting permanent instructions on: {', '.join(sorted(overlap))}",
                        )
                    )

        # 2. Summary conflicts (same record_id with divergent summaries)
        tgt_by_rec = {r.record_id: r for r in tgt_summaries}
        for ss in src_summaries:
            ts = tgt_by_rec.get(ss.record_id)
            if ts and ss.compressed_content != ts.compressed_content:
                cid = compute_sha256(f"summary:{ss.record_id}:{ss.compressed_content}:{ts.compressed_content}")[:16]
                conflicts.append(
                    MergeConflict(
                        conflict_id=cid,
                        conflict_type="summary_conflict",
                        topic=ss.topic,
                        source_value=ss.compressed_content,
                        target_value=ts.compressed_content,
                        reason=f"Divergent summaries for record {ss.record_id}",
                    )
                )

        return conflicts

    def _terms(self, pattern: re.Pattern[str], text: str) -> list[set[str]]:
        out: list[set[str]] = []
        for m in pattern.finditer(text):
            words = {
                w
                for w in re.findall(r"[a-z0-9_]+", m.group(2).lower())
                if len(w) > 2 and w not in self._STOPWORDS
            }
            if words:
                out.append(words)
        return out

    @staticmethod
    def _deduplicate_reps(
        reps: list[CompressedRepresentation],
    ) -> list[CompressedRepresentation]:
        seen: set[tuple[str, str, str]] = set()
        unique: list[CompressedRepresentation] = []
        for rep in reps:
            key = (rep.memory_class.value, rep.topic, rep.compressed_content)
            if key not in seen:
                seen.add(key)
                unique.append(rep)
        return unique

    @staticmethod
    def _has_term_overlap(a: list[set[str]], b: list[set[str]]) -> set[str]:
        matched: set[str] = set()
        for sa in a:
            for sb in b:
                shared = sa & sb
                threshold = 1 if (len(sa) == 1 or len(sb) == 1) else 2
                if len(shared) >= threshold:
                    matched |= shared
        return matched
