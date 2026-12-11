#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""录制会话回放器: 把采集到的流量变成可复现的测试资产。

用法:
    # 概览
    python replay.py fixtures/captures/login_001/ws.jsonl --summary

    # 抽出裸字节流, 喂给 frame_stats.py
    python replay.py fixtures/captures/login_001/ws.jsonl --extract out/

    # 打印时间轴(含帧间隔)
    python replay.py fixtures/captures/login_001/ws.jsonl --timeline

    # 起一个本地桩, 把服务端帧按原始节奏重放给客户端(L3 会话重演)
    python replay.py fixtures/captures/login_001/ws.jsonl --server 127.0.0.1:9000 --speed 1.0
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import sys
import time
from pathlib import Path


def load_events(path: Path) -> list[dict]:
    events: list[dict] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return events


def body_of(event: dict) -> bytes:
    if event.get("body_b64"):
        try:
            return base64.b64decode(event["body_b64"])
        except Exception:
            return b""
    if event.get("body_file"):
        path = Path(event["body_file"])
        return path.read_bytes() if path.is_file() else b""
    return b""


def cmd_summary(events: list[dict]) -> None:
    kinds: dict[str, int] = {}
    dirs: dict[str, int] = {}
    total_bytes = 0
    ws_frames = 0
    for event in events:
        kind = str(event.get("kind", "?"))
        kinds[kind] = kinds.get(kind, 0) + 1
        direction = str(event.get("dir", "?"))
        dirs[direction] = dirs.get(direction, 0) + 1
        total_bytes += int(event.get("body_len", 0))
        if kind == "ws":
            ws_frames += 1
    print(f"事件总数: {len(events)}  总载荷: {total_bytes} 字节  WS 帧: {ws_frames}")
    print("按类型:", ", ".join(f"{k}={v}" for k, v in sorted(kinds.items())))
    print("按方向:", ", ".join(f"{k}={v}" for k, v in sorted(dirs.items())))
    if events:
        first = float(events[0].get("ts", 0))
        last = float(events[-1].get("ts", 0))
        print(f"时间跨度: {last - first:.2f} 秒")
        print(f"首个事件: {events[0].get('url', '')}")
    ops: dict[int, int] = {}
    for event in events:
        code = event.get("opcode")
        if isinstance(code, int):
            ops[code] = ops.get(code, 0) + 1
    if ops:
        print("WS 协议类型(opcode):", ", ".join(f"{k}={v}" for k, v in sorted(ops.items())))


def cmd_extract(events: list[dict], out_dir: Path, with_http: bool) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    buckets: dict[str, bytearray] = {"c2s": bytearray(), "s2c": bytearray(), "all": bytearray()}
    for event in events:
        if event.get("kind") != "ws" and not with_http:
            continue
        data = body_of(event)
        if not data:
            continue
        direction = event.get("dir")
        if direction in ("c2s", "s2c"):
            buckets[direction].extend(data)
        buckets["all"].extend(data)
    for name, buf in buckets.items():
        if buf:
            path = out_dir / f"{name}.bin"
            path.write_bytes(bytes(buf))
            print(f"{path}  {len(buf)} 字节")
    print()
    print("下一步:")
    print(f"  python frame_stats.py {out_dir / 's2c.bin'}")


def cmd_timeline(events: list[dict], limit: int) -> None:
    prev = None
    for index, event in enumerate(events[:limit]):
        ts = float(event.get("ts", 0))
        delta = 0.0 if prev is None else ts - prev
        prev = ts
        data = body_of(event)
        preview = " ".join(f"{b:02x}" for b in data[:24])
        if len(data) > 24:
            preview += " ..."
        label = event.get("url", "")[-40:] if event.get("kind") == "http" else ""
        print(f"[{index:03d}] +{delta:8.3f}s {event.get('dir', '?'):>3} {len(data):>6}B  {preview}  {label}")


async def cmd_server(events: list[dict], host: str, port: int, speed: float, loops: int) -> None:
    frames: list[tuple[float, bytes]] = []
    base = None
    for event in events:
        if event.get("kind") != "ws" or event.get("dir") != "s2c":
            continue
        data = body_of(event)
        if not data:
            continue
        ts = float(event.get("ts", 0))
        if base is None:
            base = ts
        frames.append((ts - base, data))

    if not frames:
        print("没有找到 s2c 的 WS 帧, 换个文件或用 --with-http 采集时带上响应体")
        return

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer = writer.get_extra_info("peername")
        print(f"客户端接入: {peer}, 待重放 {len(frames)} 帧")
        try:
            for _ in range(loops):
                last = 0.0
                for offset, data in frames:
                    delay = (offset - last) / max(speed, 0.01)
                    if delay > 0:
                        await asyncio.sleep(min(delay, 30.0))
                    last = offset
                    writer.write(data)
                    await writer.drain()
        except (ConnectionError, asyncio.CancelledError):
            pass
        finally:
            writer.close()
            print(f"客户端断开: {peer}")

    server = await asyncio.start_server(handle, host, port)
    print(f"回放桩已启动: tcp://{host}:{port}  速度 x{speed}  循环 {loops} 次")
    print("按 Ctrl+C 停止")
    async with server:
        await server.serve_forever()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="录制会话回放器")
    parser.add_argument("file", help="events.jsonl 或 ws.jsonl")
    parser.add_argument("--summary", action="store_true", help="概览")
    parser.add_argument("--extract", metavar="OUT_DIR", help="导出裸字节流到目录")
    parser.add_argument("--with-http", action="store_true", help="导出时把 HTTP body 也算进来")
    parser.add_argument("--timeline", action="store_true", help="打印事件时间轴")
    parser.add_argument("--limit", type=int, default=50, help="时间轴最多打印多少条")
    parser.add_argument("--server", metavar="HOST:PORT", help="起回放桩, 重放 s2c 帧")
    parser.add_argument("--speed", type=float, default=1.0, help="回放速度倍率")
    parser.add_argument("--loops", type=int, default=1, help="循环次数, 0 表示无限")
    args = parser.parse_args(argv)

    path = Path(args.file)
    if not path.is_file():
        print(f"文件不存在: {path}")
        return 1
    events = load_events(path)
    if not events:
        print("没有读到事件。确认文件是采集插件产出的 events.jsonl / ws.jsonl")
        return 1

    did = False
    if args.summary or not any([args.extract, args.timeline, args.server]):
        cmd_summary(events)
        did = True
    if args.extract:
        cmd_extract(events, Path(args.extract), args.with_http)
        did = True
    if args.timeline:
        cmd_timeline(events, args.limit)
        did = True
    if args.server:
        host, _, port_text = args.server.partition(":")
        try:
            port = int(port_text)
        except ValueError:
            print("--server 格式应为 HOST:PORT")
            return 1
        try:
            asyncio.run(cmd_server(events, host, port, args.speed, args.loops))
        except KeyboardInterrupt:
            print("已停止")
        did = True
    return 0 if did else 1


if __name__ == "__main__":
    sys.exit(main())
