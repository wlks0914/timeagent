"""可插拔外部記憶介面 Adapter（Mem0 / OpenViking），不可達時自動優雅降級至 LiteMemoryProvider。"""
from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

import httpx

from .. import config
from .base import MemoryItem, MemoryProvider
from .lite import LiteMemoryProvider

log = logging.getLogger(__name__)


class OpenVikingMemoryProvider:
    """對接使用者本機或容器化 OpenViking HTTP 服務（專屬前綴隔離，雙寫本地 Lite 快取以便離線審計）。"""

    name = "openviking"

    def __init__(
        self,
        conn: sqlite3.Connection,
        memory_dir: str | Path,
        endpoint: str,
        namespace_prefix: str = "timeagent",
    ) -> None:
        self.lite = LiteMemoryProvider(conn, memory_dir)
        self.endpoint = endpoint.rstrip("/")
        clean_prefix = "/".join(seg for seg in namespace_prefix.strip("/").split("/") if seg)
        self.namespace_prefix = clean_prefix

    def _base_uri(self, namespace: str | None = None) -> str:
        parts = ["viking://user/default/memories"]
        if self.namespace_prefix:
            parts.append(self.namespace_prefix)
        if namespace:
            parts.append(namespace.strip("/"))
        return "/".join(parts)

    def remember(
        self,
        namespace: str,
        key: str,
        content: str,
        metadata: dict[str, Any] | None = None,
    ) -> MemoryItem:
        item = self.lite.remember(namespace, key, content, metadata)
        uri = f"{self._base_uri(namespace)}/{key}.md"
        try:
            resp = httpx.post(
                f"{self.endpoint}/api/v1/content/write",
                json={"uri": uri, "content": content, "mode": "replace", "wait": True},
                timeout=25.0,
            )
            if resp.status_code >= 400:
                log.debug("OpenViking 寫入回應異常 %s：%s", resp.status_code, resp.text[:200])
        except Exception as exc:
            log.debug("OpenViking 遠端寫入略過（已保存於本地 Lite）：%s", exc)
        return MemoryItem(
            namespace=item.namespace,
            key=item.key,
            content=item.content,
            metadata=item.metadata | {"uri": uri},
            updated_at=item.updated_at,
            provider=self.name,
        )

    def recall(self, query: str, namespace: str | None = None, limit: int = 8) -> list[MemoryItem]:
        target_uri = self._base_uri(namespace)
        try:
            resp = httpx.post(
                f"{self.endpoint}/api/v1/search/find",
                json={"query": query, "target_uri": target_uri, "limit": limit, "read_content": True},
                timeout=15.0,
            )
            if resp.status_code == 200:
                body = resp.json()
                raw_res = body.get("result")
                if isinstance(raw_res, dict):
                    hits = (
                        list(raw_res.get("memories") or [])
                        + list(raw_res.get("resources") or [])
                        + list(raw_res.get("items") or [])
                    )
                elif isinstance(raw_res, list):
                    hits = raw_res
                else:
                    hits = list(body.get("items") or [])
                if hits:
                    return [
                        MemoryItem(
                            namespace=namespace or "openviking",
                            key=str(h.get("uri", idx)),
                            content=str(h.get("content") or h.get("abstract") or h),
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
    cfg = config.settings
    selected = (provider_name or cfg.memory_provider or "lite").strip().lower()
    if selected == "openviking":
        prefix = getattr(cfg, "openviking_namespace_prefix", "timeagent")
        return OpenVikingMemoryProvider(conn, cfg.memory_dir, cfg.openviking_url, namespace_prefix=prefix)
    if selected == "mem0":
        return Mem0MemoryProvider(conn, cfg.memory_dir, cfg.mem0_url)
    return LiteMemoryProvider(conn, cfg.memory_dir)
