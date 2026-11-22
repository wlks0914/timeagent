"""可插拔外部記憶介面 Adapter（Mem0 / OpenViking），不可達時自動優雅降級至 LiteMemoryProvider。"""
from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

import httpx

from ..config import settings
from .base import MemoryItem, MemoryProvider
from .lite import LiteMemoryProvider

log = logging.getLogger(__name__)


class OpenVikingMemoryProvider:
    """對接使用者本機或容器化 OpenViking HTTP 服務（雙寫本地 Lite 快取以便離線審計）。"""

    name = "openviking"

    def __init__(self, conn: sqlite3.Connection, memory_dir: str | Path, endpoint: str) -> None:
        self.lite = LiteMemoryProvider(conn, memory_dir)
        self.endpoint = endpoint.rstrip("/")

    def remember(
        self,
        namespace: str,
        key: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> MemoryItem:
        item = self.lite.remember(namespace, key, content, metadata)
        try:
            httpx.post(
                f"{self.endpoint}/api/v1/memories",
                json={"uri": f"viking://user/default/memories/{namespace}/{key}.md", "content": content},
                timeout=2.5,
            )
        except Exception as exc:
            log.debug("OpenViking 遠端寫入略過（已保存於本地 Lite）：%s", exc)
        return MemoryItem(
            namespace=item.namespace,
            key=item.key,
            content=item.content,
            metadata=item.metadata,
            updated_at=item.updated_at,
            provider=self.name,
        )

    def recall(self, query: str, namespace: str | None = None, limit: int = 8) -> list[MemoryItem]:
        try:
            resp = httpx.post(
                f"{self.endpoint}/api/v1/search/find",
                json={"query": query, "limit": limit},
                timeout=2.5,
            )
            if resp.status_code == 200:
                hits = resp.json().get("result") or resp.json().get("items") or []
                if isinstance(hits, list) and hits:
                    return [
                        MemoryItem(
                            namespace=namespace or "openviking",
                            key=str(h.get("uri", idx)),
                            content=str(h.get("abstract") or h.get("content") or h),
                            metadata={"uri": h.get("uri"), "score": h.get("score")},
                            updated_at="",
                            provider=self.name,
                        )
                        for idx, h in enumerate(hits[:limit])
                    ]
        except Exception as exc:
            log.debug("OpenViking 不可達，自動降級為本地 Lite 檢索：%s", exc)
        return self.lite.recall(query, namespace=namespace, limit=limit)

    def list_all(self, namespace: str | None = None, limit: int = 50) -> list[MemoryItem]:
        return self.lite.list_all(namespace=namespace, limit=limit)


class Mem0MemoryProvider:
    """對接 Mem0 / OpenMemory REST API（不可達時自動降級至 LiteMemoryProvider）。"""

    name = "mem0"

    def __init__(self, conn: sqlite3.Connection, memory_dir: str | Path, endpoint: str) -> None:
        self.lite = LiteMemoryProvider(conn, memory_dir)
        self.endpoint = endpoint.rstrip("/")

    def remember(
        self,
        namespace: str,
        key: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> MemoryItem:
        item = self.lite.remember(namespace, key, content, metadata)
        if self.endpoint:
            try:
                httpx.post(
                    f"{self.endpoint}/memories",
                    json={"user_id": "default", "messages": [{"role": "user", "content": content}], "metadata": {"namespace": namespace, "key": key, **(metadata or {})}},
                    timeout=2.5,
                )
            except Exception as exc:
                log.debug("Mem0 寫入略過（已保存於本地 Lite）：%s", exc)
        return MemoryItem(
            namespace=item.namespace,
            key=item.key,
            content=item.content,
            metadata=item.metadata,
            updated_at=item.updated_at,
            provider=self.name,
        )

    def recall(self, query: str, namespace: str | None = None, limit: int = 8) -> list[MemoryItem]:
        if self.endpoint:
            try:
                resp = httpx.post(
                    f"{self.endpoint}/memories/search",
                    json={"user_id": "default", "query": query, "limit": limit},
                    timeout=2.5,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    items = data if isinstance(data, list) else data.get("results", [])
                    if items:
                        return [
                            MemoryItem(
                                namespace=namespace or "mem0",
                                key=str(h.get("id", idx)),
                                content=str(h.get("memory") or h.get("content") or h),
                                metadata=h.get("metadata") or {},
                                updated_at=str(h.get("updated_at") or ""),
                                provider=self.name,
                            )
                            for idx, h in enumerate(items[:limit])
                        ]
            except Exception as exc:
                log.debug("Mem0 檢索不可達，自動降級為本地 Lite：%s", exc)
        return self.lite.recall(query, namespace=namespace, limit=limit)

    def list_all(self, namespace: str | None = None, limit: int = 50) -> list[MemoryItem]:
        return self.lite.list_all(namespace=namespace, limit=limit)


def get_memory_provider(conn: sqlite3.Connection, provider_name: str | None = None) -> MemoryProvider:
    selected = (provider_name or settings.memory_provider or "lite").strip().lower()
    if selected == "openviking":
        return OpenVikingMemoryProvider(conn, settings.memory_dir, settings.openviking_url)
    if selected == "mem0":
        return Mem0MemoryProvider(conn, settings.memory_dir, settings.mem0_url)
    return LiteMemoryProvider(conn, settings.memory_dir)
