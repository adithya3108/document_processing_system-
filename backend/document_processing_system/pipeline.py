from __future__ import annotations

import hashlib
import json

from .contracts import Analyzer, Cache, DecisionEngine, InputHandler, Parser, ResponseGenerator
from .logging_utils import get_logger
from .models import PipelineResult


logger = get_logger(__name__)


class DocumentProcessingPipeline:
    def __init__(
        self,
        input_handler: InputHandler,
        parser: Parser,
        analyzer: Analyzer,
        decision_engine: DecisionEngine,
        response_generator: ResponseGenerator,
        cache: Cache | None = None,
    ) -> None:
        self.input_handler = input_handler
        self.parser = parser
        self.analyzer = analyzer
        self.decision_engine = decision_engine
        self.response_generator = response_generator
        self.cache = cache

    def run(self, source: object) -> PipelineResult:
        cache_key = self._cache_key(source)
        logger.info("Starting document processing pipeline.")
        if self.cache is not None:
            cached = self.cache.get(cache_key)
            if cached is not None:
                logger.info("Cache hit for incoming document.")
                return PipelineResult(
                    parsed_document=cached.parsed_document,
                    analysis=cached.analysis,
                    decision=cached.decision,
                    response=cached.response,
                    cache_hit=True,
                )

        logger.debug("Loading source through input handler.")
        raw_input = self.input_handler.load(source)
        logger.debug("Parsing raw input into a structured document.")
        parsed_document = self.parser.parse(raw_input)
        logger.debug("Analyzing parsed document.")
        analysis = self.analyzer.analyze(parsed_document)
        logger.debug("Applying decision engine.")
        decision = self.decision_engine.decide(analysis, parsed_document)
        logger.debug("Generating response from decision output.")
        response = self.response_generator.generate(decision, analysis, parsed_document)
        result = PipelineResult(
            parsed_document=parsed_document,
            analysis=analysis,
            decision=decision,
            response=response,
        )
        if self.cache is not None:
            self.cache.set(cache_key, result)
            logger.info("Stored pipeline result in cache.")
        logger.info("Completed document processing pipeline with intent '%s'.", decision.intent)
        return result

    @staticmethod
    def _cache_key(source: object) -> str:
        if isinstance(source, (dict, list)):
            payload = json.dumps(source, sort_keys=True)
        else:
            payload = str(source)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()
