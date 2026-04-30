from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class RawInput:
    payload: Any
    source_type: str


@dataclass(frozen=True)
class ParsedDocument:
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AnalysisResult:
    entities: dict[str, list[str]]
    signals: dict[str, Any]


@dataclass(frozen=True)
class Decision:
    intent: str
    confidence: float
    rationale: str


@dataclass(frozen=True)
class PipelineResult:
    parsed_document: ParsedDocument
    analysis: AnalysisResult
    decision: Decision
    response: str
    cache_hit: bool = False
