from __future__ import annotations

import re

from ..contracts import Analyzer
from ..logging_utils import get_logger
from ..models import AnalysisResult, ParsedDocument


logger = get_logger(__name__)


class KeywordEntityAnalyzer(Analyzer):
    EMAIL_PATTERN = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")
    DATE_PATTERN = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
    MONEY_PATTERN = re.compile(r"\$\d+(?:,\d{3})*(?:\.\d{2})?\b")

    def analyze(self, document: ParsedDocument) -> AnalysisResult:
        text = document.text
        lowered = text.lower()
        entities = {
            "emails": self.EMAIL_PATTERN.findall(text),
            "dates": self.DATE_PATTERN.findall(text),
            "amounts": self.MONEY_PATTERN.findall(text),
        }
        signals = {
            "has_invoice_terms": any(word in lowered for word in {"invoice", "payment", "amount due", "bill"}),
            "has_support_terms": any(word in lowered for word in {"help", "issue", "error", "support"}),
            "has_schedule_terms": any(word in lowered for word in {"meeting", "schedule", "appointment", "calendar"}),
            "word_count": len(text.split()),
        }
        logger.info(
            "KeywordEntityAnalyzer extracted emails=%s, dates=%s, amounts=%s.",
            len(entities["emails"]),
            len(entities["dates"]),
            len(entities["amounts"]),
        )
        return AnalysisResult(entities=entities, signals=signals)


class HeuristicSummaryAnalyzer(Analyzer):
    def analyze(self, document: ParsedDocument) -> AnalysisResult:
        text = document.text
        words = text.split()
        top_words: dict[str, int] = {}
        for word in words:
            normalized = re.sub(r"[^a-z0-9]", "", word.lower())
            if len(normalized) < 4:
                continue
            top_words[normalized] = top_words.get(normalized, 0) + 1
        ranked = sorted(top_words.items(), key=lambda item: (-item[1], item[0]))[:5]
        logger.info("HeuristicSummaryAnalyzer generated %s summary keywords.", len(ranked))
        return AnalysisResult(
            entities={"keywords": [word for word, _ in ranked]},
            signals={"summary_keywords": ranked, "word_count": len(words)},
        )
