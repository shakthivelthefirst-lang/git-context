# GitContext-AI — Demo Guide

1. Launch the application with `start_app.bat` and open `http://127.0.0.1:5173`.
2. Navigate to **Demo Center** (`/demo`). All scenarios run deterministically offline against an isolated `data/demo_gitcontext.db`.
3. Run **Scenario 1–5** or the **5-Session TaskFlow Software Development Assistant** workflow:
   - **Scenario 1**: Long Conversation Compression
   - **Scenario 2**: Instruction Preservation (Verbatim Anchors)
   - **Scenario 3**: Branching and Context Isolation
   - **Scenario 4**: Merge Conflict and Resolution
   - **Scenario 5**: Rollback and Drift Recovery
4. Switch to **DAG Explorer** (`/dag`) to inspect the interactive React Flow commit graph, **Memory Inspector** (`/memory`) to audit `KEEP`/`SUMMARIZE`/`DISCARD` decisions, and **Diff & Merge** (`/diff-merge`) to inspect commit diffs and conflict resolution.
5. Click **Reset Demo DB** at any time to wipe `data/demo_gitcontext.db` cleanly.
