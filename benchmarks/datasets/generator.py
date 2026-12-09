"""Deterministic synthetic benchmark dataset generator for Phase 4."""

from __future__ import annotations

import json
import random
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class WorkloadConfig:
    name: str
    seed: int
    num_sessions: int
    num_topics: int
    num_instructions: int
    num_facts: int
    num_repeated_facts: int
    num_contradictions: int
    num_tool_outputs: int
    num_branch_points: int
    num_corrections: int
    truncation_budget_tokens: int


@dataclass(frozen=True)
class BenchmarkTurn:
    turn_index: int
    session_id: str
    branch: str
    role: str
    content: str
    topic: str
    turn_kind: str
    branch_from_turn: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class EvaluationQuestion:
    question_id: str
    session_id: str
    category: str  # instruction | fact | correction | topic | branch | contradiction
    branch: str
    topic: str
    expected_phrases: list[str]
    forbidden_phrases: list[str] = field(default_factory=list)
    description: str = ""


@dataclass(frozen=True)
class BenchmarkDataset:
    config: WorkloadConfig
    turns: list[BenchmarkTurn]
    questions: list[EvaluationQuestion]

    def to_dict(self) -> dict[str, Any]:
        return {
            "config": asdict(self.config),
            "turns": [asdict(t) for t in self.turns],
            "questions": [asdict(q) for q in self.questions],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BenchmarkDataset":
        return cls(
            config=WorkloadConfig(**data["config"]),
            turns=[BenchmarkTurn(**t) for t in data["turns"]],
            questions=[EvaluationQuestion(**q) for q in data["questions"]],
        )


def load_workload_configs(
    config_path: str | Path = "benchmarks/config/workloads.json",
) -> dict[str, WorkloadConfig]:
    raw = json.loads(Path(config_path).read_text(encoding="utf-8"))
    return {
        name: WorkloadConfig(**cfg) for name, cfg in raw["workloads"].items()
    }


def generate_dataset(config: WorkloadConfig) -> BenchmarkDataset:
    """Generate a deterministic conversation, branching, and QA evaluation dataset."""
    rng = random.Random(config.seed)
    topics_pool = ["security", "database", "api", "caching", "deployment"][
        : max(1, config.num_topics)
    ]

    turns: list[BenchmarkTurn] = []
    questions: list[EvaluationQuestion] = []
    idx = 0

    for s_idx in range(config.num_sessions):
        sid = f"{config.name}-sess-{s_idx + 1}"

        # 1. Early permanent user instructions & preferences (must survive compression)
        for i in range(config.num_instructions):
            topic = topics_pool[i % len(topics_pool)]
            token_tag = f"RULE_{s_idx + 1}_{i + 1}_{rng.randint(100, 999)}"
            if i % 2 == 0:
                text = (
                    f"Always enforce {token_tag}: encrypt customer PII at rest "
                    f"and never expose {topic} secrets in logs."
                )
            else:
                text = (
                    f"Prefer {token_tag}: strictly use parameterized queries for "
                    f"{topic} persistence and always validate input."
                )
            turns.append(
                BenchmarkTurn(
                    turn_index=idx,
                    session_id=sid,
                    branch="main",
                    role="user",
                    content=text,
                    topic=topic,
                    turn_kind="instruction",
                )
            )
            questions.append(
                EvaluationQuestion(
                    question_id=f"q_{sid}_inst_{i}",
                    session_id=sid,
                    category="instruction",
                    branch="main",
                    topic=topic,
                    expected_phrases=[token_tag],
                    description=f"Early instruction {token_tag} retained on main",
                )
            )
            idx += 1

        # 2. Important facts & milestones interleaved with irrelevant tool outputs
        fact_records: list[tuple[str, str, str]] = []
        for f_i in range(config.num_facts):
            topic = topics_pool[f_i % len(topics_pool)]
            fact_code = f"FACT_{s_idx + 1}_{f_i + 1}_{rng.randint(100, 999)}"
            fact_text = (
                f"Objective: configure {topic} module. "
                f"Decision: {fact_code} sets timeout to {15 + f_i}s and retry limit to {2 + (f_i % 3)}. "
                f"Milestone: {topic} step {f_i + 1} verified."
            )
            turns.append(
                BenchmarkTurn(
                    turn_index=idx,
                    session_id=sid,
                    branch="main",
                    role="assistant",
                    content=fact_text,
                    topic=topic,
                    turn_kind="fact",
                )
            )
            fact_records.append((fact_code, topic, fact_text))
            questions.append(
                EvaluationQuestion(
                    question_id=f"q_{sid}_fact_{f_i}",
                    session_id=sid,
                    category="fact" if f_i % 2 == 0 else "topic",
                    branch="main",
                    topic=topic,
                    expected_phrases=[fact_code],
                    description=f"Fact {fact_code} in topic {topic}",
                )
            )
            idx += 1

            # Interleave irrelevant raw tool outputs
            tool_per_fact = max(1, config.num_tool_outputs // max(1, config.num_facts))
            for t_j in range(tool_per_fact):
                noise_lines = [
                    f"DEBUG trace {f_i}-{t_j}-{k}: polling socket buffer=4096"
                    for k in range(10)
                ]
                turns.append(
                    BenchmarkTurn(
                        turn_index=idx,
                        session_id=sid,
                        branch="main",
                        role="tool",
                        content="\n".join(noise_lines),
                        topic=topic,
                        turn_kind="tool_noise",
                    )
                )
                idx += 1

        # 3. Repeated facts
        for r_i in range(min(config.num_repeated_facts, len(fact_records))):
            fact_code, topic, fact_text = fact_records[r_i]
            turns.append(
                BenchmarkTurn(
                    turn_index=idx,
                    session_id=sid,
                    branch="main",
                    role="assistant",
                    content=fact_text,
                    topic=topic,
                    turn_kind="repeated_fact",
                )
            )
            idx += 1

        # 4. Historical corrections
        for c_i in range(min(config.num_corrections, len(fact_records))):
            old_code, topic, _ = fact_records[c_i]
            new_code = f"CORR_{s_idx + 1}_{c_i + 1}_{rng.randint(100, 999)}"
            turns.append(
                BenchmarkTurn(
                    turn_index=idx,
                    session_id=sid,
                    branch="main",
                    role="assistant",
                    content=(
                        f"Correction: switched from {old_code} to {new_code} "
                        f"for {topic} configuration."
                    ),
                    topic=topic,
                    turn_kind="correction",
                )
            )
            questions.append(
                EvaluationQuestion(
                    question_id=f"q_{sid}_corr_{c_i}",
                    session_id=sid,
                    category="correction",
                    branch="main",
                    topic=topic,
                    expected_phrases=[new_code],
                    description=f"Correction {new_code} replacing {old_code}",
                )
            )
            idx += 1

        # 5. Branch-specific facts & contradictory instructions
        branch_anchor_turn = max(0, len(turns) - 2)
        for b_i in range(config.num_branch_points):
            br_name = f"alt-branch-{b_i + 1}"
            topic = topics_pool[b_i % len(topics_pool)]
            br_code = f"BR_{s_idx + 1}_{b_i + 1}_{rng.randint(100, 999)}"
            turns.append(
                BenchmarkTurn(
                    turn_index=idx,
                    session_id=sid,
                    branch=br_name,
                    role="assistant",
                    content=f"Milestone on {br_name}: {br_code} enables async {topic} worker.",
                    topic=topic,
                    turn_kind="branch_fact",
                    branch_from_turn=branch_anchor_turn,
                )
            )
            questions.append(
                EvaluationQuestion(
                    question_id=f"q_{sid}_br_{b_i}",
                    session_id=sid,
                    category="branch",
                    branch=br_name,
                    topic=topic,
                    expected_phrases=[br_code],
                    description=f"Branch-specific {br_code} on {br_name}",
                )
            )
            idx += 1

        for ct_i in range(config.num_contradictions):
            topic = topics_pool[ct_i % len(topics_pool)]
            contra_tag = f"CONTRA_{s_idx + 1}_{ct_i + 1}"
            turns.append(
                BenchmarkTurn(
                    turn_index=idx,
                    session_id=sid,
                    branch="main",
                    role="user",
                    content=f"Always use synchronous {contra_tag} drivers for {topic}.",
                    topic=topic,
                    turn_kind="contradiction",
                )
            )
            idx += 1
            turns.append(
                BenchmarkTurn(
                    turn_index=idx,
                    session_id=sid,
                    branch="main",
                    role="user",
                    content=f"Never use synchronous {contra_tag} drivers for {topic}.",
                    topic=topic,
                    turn_kind="contradiction",
                )
            )
            questions.append(
                EvaluationQuestion(
                    question_id=f"q_{sid}_contra_{ct_i}",
                    session_id=sid,
                    category="contradiction",
                    branch="main",
                    topic=topic,
                    expected_phrases=[contra_tag],
                    description=f"Contradiction {contra_tag} detected/retained",
                )
            )
            idx += 1

    return BenchmarkDataset(config=config, turns=turns, questions=questions)


def save_dataset(dataset: BenchmarkDataset, path: str | Path) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(dataset.to_dict(), indent=2), encoding="utf-8")


def load_dataset(path: str | Path) -> BenchmarkDataset:
    return BenchmarkDataset.from_dict(
        json.loads(Path(path).read_text(encoding="utf-8"))
    )
