from __future__ import annotations

import json

from ..contracts import Parser
from ..logging_utils import get_logger
from ..models import ParsedDocument, RawInput


logger = get_logger(__name__)


class PlainTextParser(Parser):
    def parse(self, raw_input: RawInput) -> ParsedDocument:
        if raw_input.source_type not in {"text", "txt"}:
            raise ValueError("PlainTextParser only supports plain text inputs.")
        text = str(raw_input.payload).strip()
        logger.info("Parsed plain-text document with %s words.", len(text.split()))
        return ParsedDocument(text=text, metadata={"source_type": raw_input.source_type})


class JSONDocumentParser(Parser):
    def parse(self, raw_input: RawInput) -> ParsedDocument:
        if raw_input.source_type != "json":
            raise ValueError("JSONDocumentParser only supports JSON inputs.")
        payload = raw_input.payload
        if not isinstance(payload, dict):
            raise TypeError("JSON payload must be an object.")
        text_parts = [
            str(payload.get("title", "")).strip(),
            str(payload.get("body", "")).strip(),
            str(payload.get("notes", "")).strip(),
        ]
        text = "\n".join(part for part in text_parts if part)
        logger.info("Parsed JSON document with fields: %s", sorted(payload.keys()))
        return ParsedDocument(
            text=text,
            metadata={"source_type": "json", "fields": sorted(payload.keys()), "raw": json.dumps(payload)},
        )
