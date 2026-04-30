from __future__ import annotations

from .contracts import Cache
from .models import PipelineResult


class InMemoryCache(Cache):
    def __init__(self) -> None:
        self._store: dict[str, PipelineResult] = {}

    def get(self, key: str) -> PipelineResult | None:
        return self._store.get(key)

    def set(self, key: str, value: PipelineResult) -> None:
        self._store[key] = value
