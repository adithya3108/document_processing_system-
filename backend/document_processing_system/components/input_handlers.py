from __future__ import annotations

import json
from pathlib import Path

from ..contracts import InputHandler
from ..logging_utils import get_logger
from ..models import RawInput


logger = get_logger(__name__)


class TextInputHandler(InputHandler):
    def load(self, source: object) -> RawInput:
        if not isinstance(source, str):
            raise TypeError("TextInputHandler expects a string payload.")
        logger.info("Loaded text payload.")
        return RawInput(payload=source, source_type="text")


class FileInputHandler(InputHandler):
    def load(self, source: object) -> RawInput:
        path = Path(str(source))
        if not path.exists():
            raise FileNotFoundError(path)
        suffix = path.suffix.lower()
        if suffix == ".txt":
            logger.info("Loaded TXT file from %s.", path)
            return RawInput(payload=path.read_text(encoding="utf-8"), source_type="txt")
        if suffix == ".json":
            logger.info("Loaded JSON file from %s.", path)
            return RawInput(
                payload=json.loads(path.read_text(encoding="utf-8")),
                source_type="json",
            )
        raise ValueError(f"Unsupported file type: {suffix}")
