# GitContext-AI — Final 5–7 Minute Live Demonstration Script

**Mode:** 100% Offline Deterministic (`start_app.bat` → `http://127.0.0.1:5173`)

1. **[0:00–0:45] The Context Management Problem & GitContext-AI Architecture**
   - *Navigate*: **Settings / About** (`/settings`) → **Overview** (`/`)
   - *Speaking Note*: "Long-running AI agents hit context limits. Naive truncation causes context amnesia by dropping early instructions; naive summarization causes silent context drift. GitContext-AI solves this with a Git-style SHA-256 Semantic DAG and an auditable Compression Arbiter, running here completely offline on local SQLite."

2. **[0:45–1:45] Three Memory Classes & Compression Arbiter**
   - *Navigate*: **Demo Center** (`/demo`) → Click **Run Scenario** on *Scenario 1: Long Conversation Compression*, then navigate to **Memory Inspector** (`/memory`).
   - *Speaking Note*: "Here are the three memory classes: **Verbatim Anchors** (`PROTECTED: IMMUTABLE ANCHOR`, exact original wording + SHA-256 verified), **Distilled State Summaries** (compact milestones), and **Pruned Execution Ephemera** (discarded tool noise). In the **Compression Arbiter** tab, every `KEEP`, `SUMMARIZE`, and `DISCARD` decision includes its exact reason and token delta—zero silent compression."

3. **[1:45–3:00] Interactive DAG Explorer, Branching & Two-Parent Merge**
   - *Navigate*: **Demo Center** (`/demo`) → Run *Scenario 4: Merge Conflict and Resolution* → Navigate to **DAG Explorer** (`/dag`).
   - *Speaking Note*: "In our React Flow DAG Explorer, branches appear in distinct color-coded lanes. Clicking any node inspects its SHA-256 commit ID, parent links, and memory references. Notice the two-parent merge commit where `Always use ORM.` conflicted with `Never use ORM.`—GitContext-AI blocks silent overwrites and records explicit conflict resolution."

4. **[3:00–4:00] Rollback & Historical Reconstruction**
   - *Navigate*: **Demo Center** (`/demo`) → Run *Scenario 5: Rollback and Drift Recovery* → **Branch Manager** (`/branches`) & **Memory Inspector → Historical Reconstruction**.
   - *Speaking Note*: "When context drifts, rollback moves the active pointer back to a clean historical commit without deleting newer commits, and reconstructs the exact active context window."

5. **[4:00–5:30] Comparative Benchmarks & 5-Session TaskFlow Workflow**
   - *Navigate*: **Benchmark Results** (`/benchmarks`) → **Demo Center** (`/demo`) → Run *5-Session TaskFlow Software Development Assistant*.
   - *Speaking Note*: "Across synthetic small, medium, and large workloads, GitContext-AI achieves **73.03%–85.63% token reduction** while maintaining **100.00% exact-match QA accuracy and instruction retention**, compared to 0% instruction retention for Conventional Summarization and Truncation."

6. **[5:30–6:00] Conclusion & Honest Limitations**
   - *Speaking Note*: "GitContext-AI delivers version-controlled, auditable agent memory with 89/89 passing tests and real Chrome verification. Live external LLM/PostgreSQL integrations and offline package installation remain unverified in this offline environment."
