"""可插拔記憶系統抽象介面（MemoryProvider）。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass
class MemoryItem:
    namespace: str
    key: str
    content: str
    metadata: dict[str, Any]
    updated_at: str
    provider: str = "lite"


class MemoryProvider(Protocol):
    name: str

    def remember(
        self,
        namespace: str,
        key: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> MemoryItem:
        ...

    def recall(self, query: str, namespace: str | None = None, limit: int = 8) -> list[MemoryItem]:
        ...

    def list_all(self, namespace: str | None = None, limit: int = 50) -> list[MemoryItem]:
        ...
