# GitContext-AI — Phase 5 Offline Mode Report

- **Zero External Dependencies Required**: Runs completely offline with `LLM_PROVIDER=offline`, local SQLite (`SQLiteStorageBackend`), and `DeterministicTokenCounter`.
- **No Accidental Network Calls**: `LLMProviderAdapter` routes to deterministic `RuleBasedClassifier` and `ExtractiveSummarizer` when `LLM_PROVIDER=offline` or `LLM_API_KEY` is unset.
- **Secret Safety**: `Settings / About` and `System Metrics` mask API keys and clearly distinguish offline/configured status from live connectivity.
