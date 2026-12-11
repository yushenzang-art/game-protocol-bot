#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成游戏协议辅助工程骨架。

用法:
    python scaffold.py D:/work/my-bot --name my-bot --adapter both
    python scaffold.py ./my-bot --adapter mobile --force

生成内容: docs / fixtures / definitions / src / tools / tests / ops 全套骨架,
协议定义 YAML 与文档模板从 skill 的 assets/ 复制, src 下是可跑的最小实现。
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
ASSETS = SKILL_ROOT / "assets"
HERE = Path(__file__).resolve().parent

DIRS = [
    "docs",
    "fixtures/captures",
    "fixtures/sessions",
    "fixtures/actions",
    "definitions",
    "tools",
    "tests/unit",
    "tests/replay",
    "tests/longrun",
    "ops",
    "src/bot/transport",
    "src/bot/codec",
    "src/bot/protocol",
    "src/bot/session",
    "src/bot/world",
    "src/bot/brain",
    "src/bot/adapters/mobile",
    "src/bot/adapters/miniprogram",
]

FILES: dict[str, str] = {}

FILES["README.md"] = """# {name}

游戏协议辅助工程（由 game-protocol-bot skill 生成）。

## 上手顺序

1. 填 `docs/01-目标测绘.md` 的六问六答
2. `docs/03-状态机.md` 按目标协议改写
3. 跑 M1 采集: `mitmdump -s tools/capture_addon.py --set capture_dir=fixtures/captures/login_001`
4. 切帧: `python tools/frame_stats.py fixtures/captures/login_001/stream.bin --len-offset 0 --len-size 2 --endian le --header-size 4 --cmd-size 2`
5. 改 `definitions/*.yaml` 对齐真实帧结构
6. `python -m bot.app --help` 跑最小客户端

## 目录

| 目录 | 作用 |
|---|---|
| definitions/ | 协议定义（唯一真相） |
| fixtures/ | 流量与样本（只读资产） |
| src/bot/ | 内核：传输 / 编解码 / 会话 / 世界 / 决策 |
| ops/ | 调度与监控 |
| tests/ | L1~L5 分层测试 |

## 环境

```
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"
cp .env.example .env
```
"""

FILES["pyproject.toml"] = """[project]
name = "{name}"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "pyyaml>=6.0",
    "websockets>=12.0",
    "aiohttp>=3.9",
]

[project.optional-dependencies]
crypto = ["pycryptodome>=3.20"]
dev = ["pytest>=8.0", "pytest-asyncio>=0.23", "ruff>=0.5", "mypy>=1.10"]

[project.scripts]
bot = "bot.app:main"

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
markers = ["longrun: 需要长时间运行的压测"]
testpaths = ["tests"]

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.mypy]
python_version = "3.11"
strict = true

[tool.mypy.overrides]
module = ["yaml.*", "websockets.*", "aiohttp.*", "Crypto.*"]
ignore_missing_imports = true
"""

FILES[".env.example"] = """# 账号
BOT_ACCOUNT=
BOT_PASSWORD=
BOT_PLATFORM=mobile            # mobile | miniprogram

# 目标
BOT_HOST=127.0.0.1
BOT_PORT=9000
BOT_PATH=/ws

# 风控参数
BOT_MIN_INTERVAL=0.15
BOT_JITTER=0.30
BOT_MAX_RECONNECT=8

# 日志
BOT_LOG_LEVEL=INFO
BOT_LOG_FILE=var/bot.log
"""

FILES[".gitignore"] = """.venv/
__pycache__/
*.pyc
var/
.env
.pytest_cache/
.mypy_cache/
.ruff_cache/
# 原始流量不进仓库, 只保留小样本
fixtures/captures/*/
!fixtures/captures/README.md
"""

FILES["fixtures/captures/README.md"] = """原始流量放这里, 但不要提交进仓库。
命名: <场景>_<序号>, 例 login_001, move_002。

每个目录至少含:
- events.jsonl   采集插件落盘的事件流
- timeline.jsonl 人工标注的操作时间轴
- stream.bin     提取出的裸字节流(给 frame_stats.py 用)
"""

FILES["conftest.py"] = '''"""让 pytest 在未安装包时也能 import bot。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
'''

FILES["src/bot/__init__.py"] = '''"""协议辅助内核。"""

__version__ = "0.1.0"
'''

FILES["src/bot/config.py"] = '''"""配置读取, 全部走环境变量。"""

from __future__ import annotations

import os
from dataclasses import dataclass


def _env(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


def _env_int(key: str, default: int) -> int:
    raw = os.environ.get(key)
    return int(raw) if raw else default


def _env_float(key: str, default: float) -> float:
    raw = os.environ.get(key)
    return float(raw) if raw else default


@dataclass(slots=True)
class Config:
    account: str = ""
    password: str = ""
    platform: str = "mobile"
    host: str = "127.0.0.1"
    port: int = 9000
    path: str = "/ws"
    min_interval: float = 0.15
    jitter: float = 0.30
    max_reconnect: int = 8
    log_level: str = "INFO"
    log_file: str = "var/bot.log"

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            account=_env("BOT_ACCOUNT"),
            password=_env("BOT_PASSWORD"),
            platform=_env("BOT_PLATFORM", "mobile"),
            host=_env("BOT_HOST", "127.0.0.1"),
            port=_env_int("BOT_PORT", 9000),
            path=_env("BOT_PATH", "/ws"),
            min_interval=_env_float("BOT_MIN_INTERVAL", 0.15),
            jitter=_env_float("BOT_JITTER", 0.30),
            max_reconnect=_env_int("BOT_MAX_RECONNECT", 8),
            log_level=_env("BOT_LOG_LEVEL", "INFO"),
            log_file=_env("BOT_LOG_FILE", "var/bot.log"),
        )
'''

FILES["src/bot/transport/__init__.py"] = '''"""传输层, 全项目唯一的 socket 出口。"""
'''

FILES["src/bot/transport/base.py"] = '''"""传输抽象。"""

from __future__ import annotations

from abc import ABC, abstractmethod


class Transport(ABC):
    """所有传输实现的共同接口。"""

    @abstractmethod
    async def connect(self) -> None:
        """建立连接。"""

    @abstractmethod
    async def send(self, data: bytes) -> None:
        """发送一帧。"""

    @abstractmethod
    async def recv(self) -> bytes:
        """收一个完整帧(由子类负责粘包处理)。"""

    @abstractmethod
    async def close(self) -> None:
        """关闭连接。"""
'''

FILES["src/bot/transport/tcp.py"] = '''"""裸 TCP 传输, 长度前缀切帧。

长度模型从 definitions/frames.yaml 读, 这里给的是默认值。
"""

from __future__ import annotations

import asyncio

from .base import Transport


class TcpTransport(Transport):
    def __init__(
        self,
        host: str,
        port: int,
        *,
        len_size: int = 2,
        len_includes_header: bool = True,
        endian: str = "little",
    ) -> None:
        self._host = host
        self._port = port
        self._len_size = len_size
        self._len_includes_header = len_includes_header
        self._endian = endian
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None

    async def connect(self) -> None:
        self._reader, self._writer = await asyncio.open_connection(self._host, self._port)

    async def send(self, data: bytes) -> None:
        if self._writer is None:
            raise RuntimeError("transport not connected")
        self._writer.write(data)
        await self._writer.drain()

    async def recv(self) -> bytes:
        if self._reader is None:
            raise RuntimeError("transport not connected")
        head = await self._reader.readexactly(self._len_size)
        total = int.from_bytes(head, self._endian)
        rest = total if self._len_includes_header else total + self._len_size
        body = await self._reader.readexactly(rest - self._len_size)
        return head + body

    async def close(self) -> None:
        if self._writer is not None:
            self._writer.close()
            await self._writer.wait_closed()
        self._reader = None
        self._writer = None
'''

FILES["src/bot/transport/ws.py"] = '''"""WebSocket 传输(小游戏常用)。"""

from __future__ import annotations

from .base import Transport


class WsTransport(Transport):
    def __init__(self, url: str) -> None:
        self._url = url
        self._ws = None

    async def connect(self) -> None:
        import websockets

        self._ws = await websockets.connect(self._url)

    async def send(self, data: bytes) -> None:
        if self._ws is None:
            raise RuntimeError("transport not connected")
        await self._ws.send(data)

    async def recv(self) -> bytes:
        if self._ws is None:
            raise RuntimeError("transport not connected")
        msg = await self._ws.recv()
        return msg if isinstance(msg, bytes) else msg.encode()

    async def close(self) -> None:
        if self._ws is not None:
            await self._ws.close()
        self._ws = None
'''

FILES["src/bot/codec/__init__.py"] = '''"""编解码层, 只读 definitions/ 下的定义。"""
'''

FILES["src/bot/codec/frame.py"] = '''"""按 definitions/frames.yaml 切帧与组帧。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

DEFAULT_DEFINITIONS = Path("definitions")


@dataclass(slots=True)
class Frame:
    cmd: int
    payload: bytes
    raw: bytes


class FrameCodec:
    def __init__(self, definitions: Path | str = DEFAULT_DEFINITIONS) -> None:
        path = Path(definitions) / "frames.yaml"
        self.spec = yaml.safe_load(path.read_text(encoding="utf-8"))["frame"]
        self._len = self.spec["length"]
        self._cmd = self.spec["cmd"]
        self._payload = self.spec["payload"]

    def _int(self, buf: bytes, spec: dict) -> int:
        off = spec["offset"]
        size = spec["size"]
        endian = spec.get("endian", "le")
        return int.from_bytes(buf[off:off + size], "little" if endian == "le" else "big")

    def peek_length(self, buf: bytes) -> int:
        """返回整帧字节数。"""
        val = self._int(buf, self._len)
        return val if self._len.get("includes_header", True) else val + self._len["offset"] + 1

    def decode(self, raw: bytes) -> Frame:
        length = self.peek_length(raw)
        return Frame(cmd=self._int(raw, self._cmd), payload=raw[self._payload["offset"]:length], raw=raw[:length])

    def encode(self, cmd: int, payload: bytes) -> bytes:
        header_size = self._payload["offset"]
        total = header_size + len(payload)
        head = bytearray(header_size)
        if self._len.get("includes_header", True):
            value = total
        else:
            value = total - self._len["offset"] - 1
        endian = "little" if self._len.get("endian", "le") == "le" else "big"
        head[self._len["offset"]:self._len["offset"] + self._len["size"]] = value.to_bytes(
            self._len["size"], endian
        )
        cmd_endian = "little" if self._cmd.get("endian", "le") == "le" else "big"
        head[self._cmd["offset"]:self._cmd["offset"] + self._cmd["size"]] = cmd.to_bytes(
            self._cmd["size"], cmd_endian
        )
        return bytes(head) + payload


def iter_frames(blob: bytes, codec: FrameCodec) -> list[Frame]:
    """把裸流切成帧列表, 切不动就停。"""
    out: list[Frame] = []
    pos = 0
    while pos < len(blob):
        try:
            length = codec.peek_length(blob[pos:])
        except Exception:
            break
        if length <= 0 or pos + length > len(blob):
            break
        out.append(codec.decode(blob[pos:pos + length]))
        pos += length
    return out
'''

FILES["src/bot/codec/crypto.py"] = '''"""按 definitions/codec.yaml 做加解密。"""

from __future__ import annotations

from pathlib import Path

import yaml

DEFAULT_DEFINITIONS = Path("definitions")


class Codec:
    def __init__(self, definitions: Path | str = DEFAULT_DEFINITIONS) -> None:
        path = Path(definitions) / "codec.yaml"
        self.spec = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.mode = self.spec["codec"]["mode"]

    def encrypt(self, data: bytes) -> bytes:
        if self.mode == "none":
            return data
        if self.mode == "xor":
            key = bytes.fromhex(self.spec["codec"]["xor"]["key"])
            return bytes(b ^ key[i % len(key)] for i, b in enumerate(data))
        raise NotImplementedError(f"codec mode not wired yet: {self.mode}")

    def decrypt(self, data: bytes) -> bytes:
        if self.mode == "none":
            return data
        if self.mode == "xor":
            key = bytes.fromhex(self.spec["codec"]["xor"]["key"])
            return bytes(b ^ key[i % len(key)] for i, b in enumerate(data))
        raise NotImplementedError(f"codec mode not wired yet: {self.mode}")
'''

FILES["src/bot/protocol/__init__.py"] = '''"""消息号常量与协议模型。"""
'''

FILES["src/bot/protocol/opcodes.py"] = '''"""从 definitions/opcodes.yaml 生成消息号常量。"""

from __future__ import annotations

from pathlib import Path

import yaml

DEFAULT_DEFINITIONS = Path("definitions")


def load_opcodes(definitions: Path | str = DEFAULT_DEFINITIONS) -> dict[int, dict]:
    path = Path(definitions) / "opcodes.yaml"
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    out: dict[int, dict] = {}
    for key, value in raw.items():
        if not isinstance(key, int):
            continue
        out[key] = value
    return out


class Opcode:
    """用法: Opcode.LOGIN_REQ, 名字取自 opcodes.yaml 的 name 字段。"""

    _table: dict[int, dict] = {}

    @classmethod
    def load(cls, definitions: Path | str = DEFAULT_DEFINITIONS) -> None:
        cls._table = load_opcodes(definitions)

    @classmethod
    def name_of(cls, code: int) -> str:
        return cls._table.get(code, {}).get("name", f"unknown_{code:#06x}")

    @classmethod
    def code_of(cls, name: str) -> int:
        for code, meta in cls._table.items():
            if meta.get("name") == name:
                return code
        raise KeyError(name)
'''

FILES["src/bot/session/__init__.py"] = '''"""会话: 状态机、心跳、鉴权、重连。"""
'''

FILES["src/bot/session/machine.py"] = '''"""会话状态机。"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field


class State(enum.Enum):
    CONNECTING = "connecting"
    HANDSHAKING = "handshaking"
    AUTHENTICATING = "authenticating"
    ONLINE = "online"
    BUSY = "busy"
    RECONNECTING = "reconnecting"
    CLOSED = "closed"


ALLOWED: dict[State, set[State]] = {
    State.CONNECTING: {State.HANDSHAKING, State.RECONNECTING, State.CLOSED},
    State.HANDSHAKING: {State.AUTHENTICATING, State.CLOSED},
    State.AUTHENTICATING: {State.ONLINE, State.CLOSED},
    State.ONLINE: {State.BUSY, State.RECONNECTING, State.CLOSED},
    State.BUSY: {State.ONLINE, State.RECONNECTING, State.CLOSED},
    State.RECONNECTING: {State.CONNECTING, State.CLOSED},
    State.CLOSED: set(),
}


def can_send_business(state: State) -> bool:
    return state is State.ONLINE


@dataclass(slots=True)
class SessionMachine:
    state: State = State.CONNECTING
    history: list[tuple[State, State, str]] = field(default_factory=list)

    def to(self, new: State, reason: str = "") -> None:
        if new not in ALLOWED[self.state]:
            raise RuntimeError(f"illegal transition {self.state.value} -> {new.value}")
        self.history.append((self.state, new, reason))
        self.state = new
'''

FILES["src/bot/session/heartbeat.py"] = '''"""心跳保活。"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Callable as _C

Send = Callable[[], Awaitable[None]]
OnTimeout = _C[[], Awaitable[None]]


class Heartbeat:
    def __init__(self, send: Send, on_timeout: OnTimeout, interval: float = 20.0) -> None:
        self._send = send
        self._on_timeout = on_timeout
        self._interval = interval
        self._last_ack = 0.0
        self._task: asyncio.Task[None] | None = None

    def ack(self) -> None:
        self._last_ack = time.monotonic()

    def start(self) -> None:
        self._last_ack = time.monotonic()
        self._task = asyncio.create_task(self._loop())

    async def _loop(self) -> None:
        while True:
            await asyncio.sleep(self._interval)
            if time.monotonic() - self._last_ack > self._interval * 3:
                await self._on_timeout()
                return
            await self._send()

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
'''

FILES["src/bot/session/throttle.py"] = '''"""发包节流, 全部发送走这里。"""

from __future__ import annotations

import asyncio
import random
import time


class Throttle:
    def __init__(self, min_interval: float = 0.15, jitter: float = 0.30) -> None:
        self._min = min_interval
        self._jitter = jitter
        self._last = 0.0
        self._lock = asyncio.Lock()

    async def wait(self) -> None:
        async with self._lock:
            now = time.monotonic()
            target = self._last + self._min * (1 + random.uniform(-self._jitter, self._jitter))
            delay = target - now
            if delay > 0:
                await asyncio.sleep(delay)
            self._last = time.monotonic()
'''

FILES["src/bot/world/__init__.py"] = '''"""世界模型: 服务端状态的本地快照。"""
'''

FILES["src/bot/world/model.py"] = '''"""状态快照。字段名与 definitions/fields.yaml 对齐。"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class Entity:
    entity_id: int = 0
    kind: int = 0
    x: int = 0
    y: int = 0
    hp: int = 0


@dataclass(slots=True)
class World:
    server_time: int = 0
    clock_skew: int = 0
    map_id: int = 0
    self_x: int = 0
    self_y: int = 0
    hp: int = 0
    mp: int = 0
    level: int = 0
    gold: int = 0
    entities: dict[int, Entity] = field(default_factory=dict)

    def sync_time(self, local_epoch: int, server_epoch: int) -> None:
        self.server_time = server_epoch
        self.clock_skew = server_epoch - local_epoch

    def apply_entities(self, items: list[Entity]) -> None:
        for item in items:
            self.entities[item.entity_id] = item
'''

FILES["src/bot/brain/__init__.py"] = '''"""决策层: 只读世界模型, 只发意图, 不碰 socket。"""
'''

FILES["src/bot/brain/task.py"] = '''"""任务队列骨架。"""

from __future__ import annotations

from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

Step = Callable[[], Awaitable[bool]]


@dataclass(slots=True)
class Task:
    name: str
    steps: list[Step]

    def __post_init__(self) -> None:
        self._queue: deque[Step] = deque(self.steps)

    @property
    def done(self) -> bool:
        return not self._queue

    async def tick(self) -> bool:
        """执行一步, 返回是否还要继续。"""
        if not self._queue:
            return False
        step = self._queue[0]
        ok = await step()
        if ok:
            self._queue.popleft()
        return True
'''

FILES["src/bot/brain/rules.py"] = '''"""规则引擎骨架: 条件 -> 动作。"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ..world.model import World

Condition = Callable[[World], bool]
Action = Callable[[World], str]


@dataclass(slots=True)
class Rule:
    name: str
    when: Condition
    then: Action


def pick(world: World, rules: list[Rule]) -> str | None:
    for rule in rules:
        if rule.when(world):
            return rule.then(world)
    return None
'''

FILES["src/bot/adapters/__init__.py"] = '''"""平台适配器: 手游 / 小程序。"""
'''

FILES["src/bot/adapters/base.py"] = '''"""登录态来源的统一接口。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(slots=True)
class Session:
    token: str = ""
    openid: str = ""
    expires_at: int = 0


class SessionSource(Protocol):
    async def get_session(self, account: str) -> Session: ...
'''

FILES["src/bot/adapters/mobile/__init__.py"] = '''"""安卓手游适配器。"""
'''

FILES["src/bot/adapters/mobile/session_source.py"] = '''"""手游登录态: 账号票据 -> 会话。

真实实现接服务端换票接口; 这里给出结构。
"""

from __future__ import annotations

import time

from ..base import Session


class MobileSessionSource:
    def __init__(self, password: str = "") -> None:
        self._password = password

    async def get_session(self, account: str) -> Session:
        # TODO: 调登录接口换票
        return Session(token="", openid=account, expires_at=int(time.time()) + 3600)
'''

FILES["src/bot/adapters/miniprogram/__init__.py"] = '''"""微信小程序/小游戏适配器。"""
'''

FILES["src/bot/adapters/miniprogram/session_source.py"] = '''"""小程序登录态池。

wx.login 的 code 一次性、约 5 分钟过期, 所以要提前换票并缓存。
"""

from __future__ import annotations

import time

from ..base import Session


class MiniProgramSessionSource:
    def __init__(self, refresh_before: int = 60) -> None:
        self._pool: dict[str, Session] = {}
        self._refresh_before = refresh_before

    async def get_session(self, account: str) -> Session:
        cached = self._pool.get(account)
        now = int(time.time())
        if cached and cached.expires_at - now > self._refresh_before:
            return cached
        fresh = await self._refresh(account)
        self._pool[account] = fresh
        return fresh

    async def _refresh(self, account: str) -> Session:
        # TODO: 用真实客户端批量换票, 或直连换票接口造参数
        return Session(token="", openid=account, expires_at=int(time.time()) + 300)
'''

FILES["src/bot/app.py"] = '''"""最小可运行客户端骨架。

只负责把传输、编解码、会话串起来, 不做业务决策。
"""

from __future__ import annotations

import argparse
import asyncio
import logging

from .codec.crypto import Codec
from .codec.frame import FrameCodec
from .config import Config
from .protocol.opcodes import Opcode
from .session.machine import State, SessionMachine
from .session.throttle import Throttle
from .transport.tcp import TcpTransport

LOG = logging.getLogger("bot")


async def run(cfg: Config) -> None:
    codec = FrameCodec()
    crypto = Codec()
    Opcode.load()
    throttle = Throttle(cfg.min_interval, cfg.jitter)
    machine = SessionMachine()

    transport = TcpTransport(cfg.host, cfg.port) if cfg.platform == "mobile" else TcpTransport(cfg.host, cfg.port)
    await transport.connect()
    machine.to(State.HANDSHAKING, "connected")

    login = Opcode.code_of("login_req")
    payload = crypto.encrypt(b"")
    await throttle.wait()
    await transport.send(codec.encode(login, payload))
    machine.to(State.AUTHENTICATING, "login sent")

    while True:
        raw = await transport.recv()
        frame = codec.decode(raw)
        plain = crypto.decrypt(frame.payload)
        LOG.info("recv opcode=%s len=%d plain=%s", Opcode.name_of(frame.cmd), len(raw), plain[:32].hex())
        if machine.state is State.AUTHENTICATING:
            machine.to(State.ONLINE, "login ok")


def main() -> None:
    parser = argparse.ArgumentParser(description="协议辅助最小客户端")
    parser.add_argument("--run", action="store_true", help="启动客户端")
    args = parser.parse_args()
    cfg = Config.from_env()
    logging.basicConfig(level=cfg.log_level, format="%(asctime)s %(levelname)s %(message)s")
    if not args.run:
        print("配置:", cfg)
        print("加 --run 启动客户端")
        return
    asyncio.run(run(cfg))


if __name__ == "__main__":
    main()
'''

FILES["tests/unit/test_frame_roundtrip.py"] = '''"""L1: 编解码往返。"""

from __future__ import annotations

import pytest

from bot.codec.frame import FrameCodec


def test_encode_decode_roundtrip() -> None:
    codec = FrameCodec()
    payload = b"\\x01\\x02\\x03\\x04"
    raw = codec.encode(0x1001, payload)
    frame = codec.decode(raw)
    assert frame.cmd == 0x1001
    assert frame.payload == payload
    assert len(frame.raw) == len(raw)


def test_length_field_matches() -> None:
    codec = FrameCodec()
    raw = codec.encode(0x2001, b"\\x00" * 10)
    assert codec.peek_length(raw) == len(raw)
'''

FILES["tools/capture_addon.py"] = '''"""mitmproxy 采集插件(占位, 由 skill 的 scripts/capture_addon.py 覆盖)。

用法: mitmdump -s tools/capture_addon.py --set capture_dir=fixtures/captures/login_001
"""

from __future__ import annotations


def main() -> None:
    print("把 skill 里的 scripts/capture_addon.py 复制到这里")


if __name__ == "__main__":
    main()
'''

FILES["tools/frame_stats.py"] = '''"""切帧统计(占位, 由 skill 的 scripts/frame_stats.py 覆盖)。"""

if __name__ == "__main__":
    print("把 skill 里的 scripts/frame_stats.py 复制到这里")
'''

FILES["ops/scheduler.py"] = '''"""多开调度骨架。"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable


class Scheduler:
    def __init__(self, concurrency: int = 5) -> None:
        self._sem = asyncio.Semaphore(concurrency)

    async def run(self, job: Callable[[], Awaitable[None]]) -> None:
        async with self._sem:
            await job()
'''

FILES["ops/monitor.py"] = '''"""五个核心指标的采集骨架。"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class Metrics:
    sessions_online: int = 0
    session_minutes: list[float] = field(default_factory=list)
    tasks_done: int = 0
    tasks_total: int = 0
    parse_errors: int = 0
    frames_total: int = 0
    account_flags: int = 0

    def snapshot(self) -> dict[str, float]:
        done_rate = self.tasks_done / self.tasks_total if self.tasks_total else 0.0
        error_rate = self.parse_errors / self.frames_total if self.frames_total else 0.0
        median = sorted(self.session_minutes)[len(self.session_minutes) // 2] if self.session_minutes else 0.0
        return {
            "在线中位数(分钟)": median,
            "任务完成率": round(done_rate, 4),
            "协议异常率": round(error_rate, 4),
            "账号异常数": float(self.account_flags),
            "在线会话": float(self.sessions_online),
        }
'''


def build(root: Path, name: str, adapter: str) -> list[Path]:
    created: list[Path] = []

    for rel in DIRS:
        path = root / rel
        path.mkdir(parents=True, exist_ok=True)
        created.append(path)

    for rel, body in FILES.items():
        if rel.startswith("src/bot/adapters/mobile") and adapter == "miniprogram":
            continue
        if rel.startswith("src/bot/adapters/miniprogram") and adapter == "mobile":
            continue
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body.replace("{name}", name), encoding="utf-8")
        created.append(path)

    # definitions / docs 模板
    for src_dir, dst_dir in ((ASSETS / "definitions", root / "definitions"), (ASSETS / "docs", root / "docs")):
        if not src_dir.is_dir():
            continue
        (root / dst_dir.relative_to(root)).mkdir(parents=True, exist_ok=True)
        for src in sorted(src_dir.glob("*")):
            if src.is_file():
                dst = dst_dir / src.name
                shutil.copy2(src, dst)
                created.append(dst)

    # 采集与统计脚本
    for script_name in ("capture_addon.py", "frame_stats.py", "replay.py"):
        src = HERE / script_name
        if src.is_file():
            dst = root / "tools" / script_name
            shutil.copy2(src, dst)
            created.append(dst)

    return created


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成游戏协议辅助工程骨架")
    parser.add_argument("target", help="目标目录")
    parser.add_argument("--name", default="protocol-bot", help="项目名(默认 protocol-bot)")
    parser.add_argument("--adapter", choices=["mobile", "miniprogram", "both"], default="both")
    parser.add_argument("--force", action="store_true", help="目标目录非空时仍然写入")
    args = parser.parse_args(argv)

    root = Path(args.target).expanduser().resolve()
    if root.exists() and any(root.iterdir()) and not args.force:
        print(f"目标目录非空: {root}")
        print("换一个目录, 或加 --force 覆盖写入(不删除已有文件)")
        return 1

    root.mkdir(parents=True, exist_ok=True)
    created = build(root, args.name, args.adapter)

    print(f"已生成 {len(created)} 项: {root}")
    print()
    print("下一步:")
    print("  1. 填 docs/01-目标测绘.md 的六问六答")
    print("  2. 采集: mitmdump -s tools/capture_addon.py --set capture_dir=fixtures/captures/login_001")
    print("  3. 切帧: python tools/frame_stats.py <stream.bin> --len-offset 0 --len-size 2 --endian le --header-size 4")
    print("  4. 改 definitions/*.yaml 对齐真实帧结构")
    print("  5. 装依赖: python -m venv .venv && .venv/Scripts/pip install -e \".[dev]\"")
    print("  6. 跑: python -m bot.app --help")
    return 0


if __name__ == "__main__":
    sys.exit(main())
