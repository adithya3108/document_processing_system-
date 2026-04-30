from __future__ import annotations

from ..contracts import ResponseGenerator
from ..models import AnalysisResult, Decision, ParsedDocument


class TemplateResponseGenerator(ResponseGenerator):
    def generate(
        self,
        decision: Decision,
        analysis: AnalysisResult,
        document: ParsedDocument,
    ) -> str:
        if decision.intent == "invoice":
            amounts = ", ".join(analysis.entities.get("amounts", [])) or "no explicit amount"
            return f"Invoice document detected. Extracted amounts: {amounts}. Suggested next step: route to billing review."
        if decision.intent == "support":
            emails = ", ".join(analysis.entities.get("emails", [])) or "no sender email found"
            return f"Support-style request detected. Contact signals: {emails}. Suggested next step: create a support case."
        if decision.intent == "scheduling":
            dates = ", ".join(analysis.entities.get("dates", [])) or "no explicit date found"
            return f"Scheduling-related content detected. Mentioned dates: {dates}. Suggested next step: send to calendar workflow."
        if decision.intent == "empty":
            return "The submitted document is empty, so no action was taken."
        preview = " ".join(document.text.split()[:20])
        return f"General document detected. Preview: {preview}"
