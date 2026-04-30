from __future__ import annotations

from abc import ABC, abstractmethod

from .models import AnalysisResult, Decision, ParsedDocument, PipelineResult, RawInput


class InputHandler(ABC):
    @abstractmethod
    def load(self, source: object) -> RawInput:
        raise NotImplementedError


class Parser(ABC):
    @abstractmethod
    def parse(self, raw_input: RawInput) -> ParsedDocument:
        raise NotImplementedError


class Analyzer(ABC):
    @abstractmethod
    def analyze(self, document: ParsedDocument) -> AnalysisResult:
        raise NotImplementedError


class DecisionEngine(ABC):
    @abstractmethod
    def decide(self, analysis: AnalysisResult, document: ParsedDocument) -> Decision:
        raise NotImplementedError


class ResponseGenerator(ABC):
    @abstractmethod
    def generate(
        self,
        decision: Decision,
        analysis: AnalysisResult,
        document: ParsedDocument,
    ) -> str:
        raise NotImplementedError


class Cache(ABC):
    @abstractmethod
    def get(self, key: str) -> PipelineResult | None:
        raise NotImplementedError

    @abstractmethod
    def set(self, key: str, value: PipelineResult) -> None:
        raise NotImplementedError
