# GitContext-AI — Phase 5 UI Audit

## 1. Navigation & Structure Gaps
- Current `NAV_PAGES` has 7 pages; Phase 5 requires 9 pages:
  1. `Overview`
  2. `DAG Explorer`
  3. `Memory Inspector`
  4. `Branch Manager`
  5. `Diff & Merge`
  6. `Benchmark Results`
  7. `System Metrics`
  8. `Demo Center` *(Missing)*
  9. `Settings / About` *(Missing)*

## 2. Page-by-Page Findings
- **Overview (`ui/pages/overview.py`)**: Displays metrics, 5 charts, recent commits, and system health; missing a **Recent Arbiter Decisions** table (`KEEP` / `SUMMARIZE` / `DISCARD` with explanation).
- **DAG Explorer (`ui/pages/dag_explorer.py`)**: Displays Plotly DAG, search/filters, Commit Inspector, and `Inspect Commit in Memory Inspector`; missing quick **Navigate to Parent Commit**, **Compare Two Commits** shortcut, **Switch to Commit's Branch** shortcut, **View Historical Context** expander, and **Memory Composition** breakdown in Commit Inspector.
- **Memory Inspector (`ui/pages/memory_inspector.py`)**: Clean 6-tab layout; can highlight protected Verbatim Anchors more clearly with explicit protection badges and token savings summary on Distilled Summaries.
- **Benchmark Results (`ui/pages/benchmarks.py`)**: Displays persisted Phase 4 results and charts; missing **Strategy selector**, **Methodology explanation**, **Exportable CSV/JSON download buttons**, and explicit disclosure notes (e.g., negative token reduction on Full History due to role/topic formatting headers, and synthetic-dataset scope of 73.03%–85.63% / 100% QA accuracy).
- **Demo Risk**: Currently no isolated `Demo Center` or 5-session realistic AI agent workflow; running demos against default `gitcontext.db` would pollute user state unless isolated in a dedicated `demo_gitcontext.db` / `:memory:` or scratch path with a **Reset Demo** button.
