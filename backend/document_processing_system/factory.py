from __future__ import annotations

from dataclasses import dataclass

from .cache import InMemoryCache
from .components.analyzers import HeuristicSummaryAnalyzer, KeywordEntityAnalyzer
from .components.decision_engines import RuleBasedDecisionEngine
from .components.input_handlers import FileInputHandler, TextInputHandler
from .components.parsers import JSONDocumentParser, PlainTextParser
from .components.response_generators import TemplateResponseGenerator
from .logging_utils import get_logger
from .pipeline import DocumentProcessingPipeline


logger = get_logger(__name__)


@dataclass(frozen=True)
class PipelineConfig:
    input_handler: str
    parser: str
    analyzer: str
    decision_engine: str = "rule_based"
    response_generator: str = "template"
    cache_enabled: bool = True


class PipelineFactory:
    _input_handlers = {
        "text": TextInputHandler,
        "file": FileInputHandler,
    }
    _parsers = {
        "plain_text": PlainTextParser,
        "json": JSONDocumentParser,
    }
    _analyzers = {
        "keyword_entity": KeywordEntityAnalyzer,
        "heuristic_summary": HeuristicSummaryAnalyzer,
    }
    _decision_engines = {
        "rule_based": RuleBasedDecisionEngine,
    }
    _response_generators = {
        "template": TemplateResponseGenerator,
    }

    @classmethod
    def build(cls, config: PipelineConfig) -> DocumentProcessingPipeline:
        logger.info(
            "Building pipeline with input_handler=%s, parser=%s, analyzer=%s, decision_engine=%s, response_generator=%s, cache_enabled=%s",
            config.input_handler,
            config.parser,
            config.analyzer,
            config.decision_engine,
            config.response_generator,
            config.cache_enabled,
        )
        cache = InMemoryCache() if config.cache_enabled else None
        return DocumentProcessingPipeline(
            input_handler=cls._input_handlers[config.input_handler](),
            parser=cls._parsers[config.parser](),
            analyzer=cls._analyzers[config.analyzer](),
            decision_engine=cls._decision_engines[config.decision_engine](),
            response_generator=cls._response_generators[config.response_generator](),
            cache=cache,
        )
