"""Pure-Python DAG layout, filtering, ancestry, and branch summary logic."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from gitcontext.engine import GitContextEngine
from gitcontext.models import Branch, ContextCommit

BRANCH_LANE_COLORS = [
    "#3B82F6",  # Blue
    "#A855F7",  # Purple
    "#22C55E",  # Green
    "#F59E0B",  # Amber
    "#38BDF8",  # Sky
    "#F472B6",  # Pink
    "#2DD4BF",  # Teal
]


@dataclass(frozen=True)
class DAGNodeView:
    """Positioned commit node for the DAG Explorer."""

    commit: ContextCommit
    x: int
    y: int
    lane_branch: str
    color: str
    is_head: bool
    branch_heads: tuple[str, ...]
    short_hash: str


@dataclass(frozen=True)
class DAGEdgeView:
    """Directed parent -> child edge in the DAG."""

    parent_id: str
    child_id: str
    x0: int
    y0: int
    x1: int
    y1: int
    is_merge_edge: bool


@dataclass(frozen=True)
class BranchSummary:
    """Branch metadata for the Branch Visualization panel."""

    name: str
    head_commit_id: str | None
    head_short: str
    commit_count: int
    latest_timestamp: str
    is_active: bool
    color: str


@dataclass(frozen=True)
class DAGSnapshot:
    """Complete read-only DAG state for a session."""

    session_id: str
    nodes: list[DAGNodeView]
    nodes_by_id: dict[str, DAGNodeView]
    edges: list[DAGEdgeView]
    branches: list[BranchSummary]
    active_branch: str
    active_head_id: str | None
    topics: list[str]
    missing_parent_warnings: list[str]
    children_map: dict[str, list[str]]


def compute_ancestors(
    commit_id: str, nodes_by_id: dict[str, DAGNodeView]
) -> set[str]:
    """Return all ancestor commit IDs reachable from commit_id (excluding itself)."""
    ancestors: set[str] = set()
    node = nodes_by_id.get(commit_id)
    if node is None:
        return ancestors
    queue = deque(node.commit.parent_commit_ids)
    while queue:
        pid = queue.popleft()
        if pid in ancestors or pid not in nodes_by_id:
            continue
        ancestors.add(pid)
        queue.extend(nodes_by_id[pid].commit.parent_commit_ids)
    return ancestors


def compute_descendants(
    commit_id: str, children_map: dict[str, list[str]]
) -> set[str]:
    """Return all descendant commit IDs reachable from commit_id (excluding itself)."""
    descendants: set[str] = set()
    queue = deque(children_map.get(commit_id, []))
    while queue:
        cid = queue.popleft()
        if cid in descendants:
            continue
        descendants.add(cid)
        queue.extend(children_map.get(cid, []))
    return descendants


def build_dag_snapshot(engine: GitContextEngine, session_id: str) -> DAGSnapshot:
    """Load commits and branches in batch and compute a deterministic Git-lane DAG."""
    commits = engine.list_commits(session_id)
    branches = engine.storage.list_branches(session_id)
    ptr = engine.storage.get_active_pointer(session_id)

    active_branch = ptr.active_branch if ptr else "main"
    active_head_id = ptr.active_commit_id if ptr else None

    if not commits:
        return DAGSnapshot(
            session_id=session_id,
            nodes=[],
            nodes_by_id={},
            edges=[],
            branches=[
                BranchSummary(
                    name=b.name,
                    head_commit_id=b.head_commit_id,
                    head_short=b.head_commit_id[:10] if b.head_commit_id else "None",
                    commit_count=0,
                    latest_timestamp="Not available",
                    is_active=b.name == active_branch,
                    color=BRANCH_LANE_COLORS[idx % len(BRANCH_LANE_COLORS)],
                )
                for idx, b in enumerate(branches)
            ],
            active_branch=active_branch,
            active_head_id=active_head_id,
            topics=[],
            missing_parent_warnings=[],
            children_map={},
        )

    commits_by_id = {c.commit_id: c for c in commits}

    # Order branches with 'main' first, then remaining branches deterministically.
    ordered_branches: list[Branch] = sorted(
        branches, key=lambda b: (0 if b.name == "main" else 1, b.created_at, b.name)
    )
    lane_index: dict[str, int] = {
        b.name: idx for idx, b in enumerate(ordered_branches)
    }
    branch_colors: dict[str, str] = {
        b.name: BRANCH_LANE_COLORS[idx % len(BRANCH_LANE_COLORS)]
        for idx, b in enumerate(ordered_branches)
    }

    # Assign each commit to a primary branch lane via first-parent walk from each head.
    commit_lane: dict[str, str] = {}
    branch_reachable_counts: dict[str, int] = {}

    for b in ordered_branches:
        if not b.head_commit_id or b.head_commit_id not in commits_by_id:
            branch_reachable_counts[b.name] = 0
            continue
        # Count all reachable commits for branch summary
        seen_all: set[str] = set()
        q = deque([b.head_commit_id])
        while q:
            cid = q.popleft()
            if cid in seen_all or cid not in commits_by_id:
                continue
            seen_all.add(cid)
            q.extend(commits_by_id[cid].parent_commit_ids)
        branch_reachable_counts[b.name] = len(seen_all)

        # First-parent walk to assign primary lane
        curr: str | None = b.head_commit_id
        visited_fp: set[str] = set()
        while curr and curr in commits_by_id and curr not in visited_fp:
            visited_fp.add(curr)
            if curr not in commit_lane:
                commit_lane[curr] = b.name
            parents = commits_by_id[curr].parent_commit_ids
            curr = parents[0] if parents else None

    fallback_lane = ordered_branches[0].name if ordered_branches else "main"
    if fallback_lane not in lane_index:
        lane_index[fallback_lane] = 0
        branch_colors[fallback_lane] = BRANCH_LANE_COLORS[0]

    head_map: dict[str, list[str]] = {}
    for b in ordered_branches:
        if b.head_commit_id:
            head_map.setdefault(b.head_commit_id, []).append(b.name)

    nodes: list[DAGNodeView] = []
    nodes_by_id: dict[str, DAGNodeView] = {}
    children_map: dict[str, list[str]] = {c.commit_id: [] for c in commits}

    for idx, c in enumerate(commits):
        lane_name = commit_lane.get(c.commit_id, fallback_lane)
        y_pos = -lane_index.get(lane_name, 0)
        color = branch_colors.get(lane_name, "#3B82F6")
        node = DAGNodeView(
            commit=c,
            x=idx,
            y=y_pos,
            lane_branch=lane_name,
            color=color,
            is_head=(c.commit_id == active_head_id),
            branch_heads=tuple(head_map.get(c.commit_id, [])),
            short_hash=c.commit_id[:8],
        )
        nodes.append(node)
        nodes_by_id[c.commit_id] = node

    edges: list[DAGEdgeView] = []
    missing_parent_warnings: list[str] = []
    for c in commits:
        child_node = nodes_by_id[c.commit_id]
        for p_idx, pid in enumerate(c.parent_commit_ids):
            parent_node = nodes_by_id.get(pid)
            if parent_node is None:
                missing_parent_warnings.append(
                    f"Commit {c.commit_id[:10]} references missing parent {pid[:10]}"
                )
                continue
            children_map[pid].append(c.commit_id)
            edges.append(
                DAGEdgeView(
                    parent_id=pid,
                    child_id=c.commit_id,
                    x0=parent_node.x,
                    y0=parent_node.y,
                    x1=child_node.x,
                    y1=child_node.y,
                    is_merge_edge=(c.is_merge and p_idx > 0),
                )
            )

    branch_summaries = [
        BranchSummary(
            name=b.name,
            head_commit_id=b.head_commit_id,
            head_short=b.head_commit_id[:10] if b.head_commit_id else "None",
            commit_count=branch_reachable_counts.get(b.name, 0),
            latest_timestamp=(
                commits_by_id[b.head_commit_id].timestamp
                if b.head_commit_id and b.head_commit_id in commits_by_id
                else "Not available"
            ),
            is_active=(b.name == active_branch),
            color=branch_colors.get(b.name, "#3B82F6"),
        )
        for b in ordered_branches
    ]

    topics = sorted({c.topic for c in commits})

    return DAGSnapshot(
        session_id=session_id,
        nodes=nodes,
        nodes_by_id=nodes_by_id,
        edges=edges,
        branches=branch_summaries,
        active_branch=active_branch,
        active_head_id=active_head_id,
        topics=topics,
        missing_parent_warnings=missing_parent_warnings,
        children_map=children_map,
    )


def filter_dag_nodes(
    snapshot: DAGSnapshot,
    branch_filter: str = "All",
    topic_filter: str = "All",
    hash_query: str = "",
    date_start: str = "",
    date_end: str = "",
) -> list[DAGNodeView]:
    """Filter DAG nodes by branch reachability, topic, hash prefix, and date range."""
    allowed_ids: set[str] | None = None
    if branch_filter != "All":
        target_branch = next(
            (b for b in snapshot.branches if b.name == branch_filter), None
        )
        if target_branch and target_branch.head_commit_id:
            allowed_ids = {target_branch.head_commit_id} | compute_ancestors(
                target_branch.head_commit_id, snapshot.nodes_by_id
            )
        else:
            allowed_ids = set()

    q = hash_query.strip().lower()
    result: list[DAGNodeView] = []
    for n in snapshot.nodes:
        if allowed_ids is not None and n.commit.commit_id not in allowed_ids:
            continue
        if topic_filter != "All" and n.commit.topic != topic_filter:
            continue
        if q and q not in n.commit.commit_id.lower():
            continue
        ts_day = n.commit.timestamp[:10]
        if date_start and ts_day < date_start:
            continue
        if date_end and ts_day > date_end:
            continue
        result.append(n)
    return result

