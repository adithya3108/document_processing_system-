from __future__ import annotations

from ..contracts import DecisionEngine
from ..logging_utils import get_logger
from ..models import AnalysisResult, Decision, ParsedDocument


logger = get_logger(__name__)


class RuleBasedDecisionEngine(DecisionEngine):
    def decide(self, analysis: AnalysisResult, document: ParsedDocument) -> Decision:
        signals = analysis.signals
        entities = analysis.entities

        if signals.get("has_invoice_terms") or entities.get("amounts"):
            logger.info("Decision engine classified document as invoice.")
            return Decision(intent="invoice", confidence=0.94, rationale="Detected invoice/payment signals.")
        if signals.get("has_support_terms"):
            logger.info("Decision engine classified document as support.")
            return Decision(intent="support", confidence=0.9, rationale="Detected troubleshooting/support language.")
        if signals.get("has_schedule_terms") or entities.get("dates"):
            logger.info("Decision engine classified document as scheduling.")
            return Decision(intent="scheduling", confidence=0.88, rationale="Detected scheduling/date context.")
        if document.text.strip():
            logger.info("Decision engine classified document as general.")
            return Decision(intent="general", confidence=0.7, rationale="Defaulted to general document handling.")
        logger.info("Decision engine classified document as empty.")
        return Decision(intent="empty", confidence=1.0, rationale="Input document is empty.")
