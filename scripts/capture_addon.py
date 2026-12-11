#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mitmproxy 采集插件: HTTP 与 WebSocket 全量落盘 + 时间轴。

用法:
    mitmdump -s capture_addon.py --set capture_dir=fixtures/captures/login_001

落盘:
    <capture_dir>/events.jsonl    每行一个事件(HTTP 请求/响应、WS 帧)
    <capture_dir>/ws.jsonl        只含 WebSocket 帧, 方便直接喂 replay.py
    <capture_dir>/blobs/          大 body 单独存, 以 sha256 命名
    <capture_dir>/timeline.jsonl  空文件, 人工填操作标注

事件格式:
    {"ts": 1700000000.123, "kind": "http", "dir": "c2s", "id": "flow-1",
     "method": "POST", "url": "https://host/path", "headers": {...}, "body_b64": "..."}
    {"ts": 1700000000.456, "kind": "ws", "id": "flow-1", "dir": "s2c",
     "opcode": 2, "body_b64": "..."}
"""

from __future__ import annotations

import base64
import hashlib
import json
import time
from pathlib import Path

try:
    from mitmproxy import ctx
except Exception:  # 允许直接 python capture_addon.py 看帮助
    ctx = None  # type: ignore[assignment]

MAX_INLINE_BODY = 64 * 1024


class Capture:
    def __init__(self) -> None:
        self.root = Path("fixtures/captures/login_001")
        self.events = None
        self.ws = None
        self.blobs = None

    def load(self, loader) -> None:  # type: ignore[no-untyped-def]
        loader.add_option(
            name="capture_dir",
            typespec=str,
            default="fixtures/captures/login_001",
            help="采集输出目录",
        )

    def configure(self, updated) -> None:  # type: ignore[no-untyped-def]
        if "capture_dir" in updated and ctx is not None:
            self.root = Path(ctx.options.capture_dir)
            self._open()

    def _open(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self.blobs = self.root / "blobs"
        self.blobs.mkdir(exist_ok=True)
        self.events = (self.root / "events.jsonl").open("a", encoding="utf-8")
        self.ws = (self.root / "ws.jsonl").open("a", encoding="utf-8")
        timeline = self.root / "timeline.jsonl"
        if not timeline.exists():
            timeline.write_text(
                "# 人工标注操作时间轴: 每行 {\"ts\": 1700000000.0, \"action\": \"click_login\", \"note\": \"\"}\n",
                encoding="utf-8",
            )

    def _emit(self, record: dict) -> None:
        if self.events is None:
            self._open()
        assert self.events is not None
        self.events.write(json.dumps(record, ensure_ascii=False) + "\n")
        self.events.flush()

    def _body(self, body: bytes) -> dict:
        if not body:
            return {"body_b64": ""}
        if len(body) <= MAX_INLINE_BODY:
            return {"body_b64": base64.b64encode(body).decode(), "body_len": len(body)}
        digest = hashlib.sha256(body).hexdigest()
        assert self.blobs is not None
        (self.blobs / digest).write_bytes(body)
        return {"body_file": f"blobs/{digest}", "body_len": len(body)}

    @staticmethod
    def _headers(message) -> dict:  # type: ignore[no-untyped-def]
        try:
            return {k: v for k, v in message.headers.items()}
        except Exception:
            return {}

    def request(self, flow) -> None:  # type: ignore[no-untyped-def]
        record = {
            "ts": time.time(),
            "kind": "http",
            "dir": "c2s",
            "id": flow.id,
            "method": flow.request.method,
            "url": flow.request.pretty_url,
            "headers": self._headers(flow.request),
        }
        record.update(self._body(flow.request.raw_content or b""))
        self._emit(record)

    def response(self, flow) -> None:  # type: ignore[no-untyped-def]
        record = {
            "ts": time.time(),
            "kind": "http",
            "dir": "s2c",
            "id": flow.id,
            "status": flow.response.status_code,
            "url": flow.request.pretty_url,
            "headers": self._headers(flow.response),
        }
        record.update(self._body(flow.response.raw_content or b""))
        self._emit(record)

    def websocket_message(self, flow) -> None:  # type: ignore[no-untyped-def]
        message = flow.websocket.messages[-1]
        record = {
            "ts": time.time(),
            "kind": "ws",
            "id": flow.id,
            "dir": "c2s" if message.from_client else "s2c",
            "opcode": int(message.type.value) if hasattr(message.type, "value") else 0,
            "url": flow.request.pretty_url,
        }
        record.update(self._body(message.content or b""))
        self._emit(record)
        if self.ws is not None:
            self.ws.write(json.dumps(record, ensure_ascii=False) + "\n")
            self.ws.flush()

    def error(self, flow) -> None:  # type: ignore[no-untyped-def]
        self._emit(
            {
                "ts": time.time(),
                "kind": "error",
                "id": flow.id,
                "dir": "s2c",
                "url": getattr(flow.request, "pretty_url", ""),
                "error": str(flow.error),
            }
        )


addons = [Capture()]


def main() -> None:
    print(__doc__)


if __name__ == "__main__":
    main()
