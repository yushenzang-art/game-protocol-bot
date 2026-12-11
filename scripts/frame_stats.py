#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""裸流量切帧统计: 自动试多种长度前缀模型并打分。

用法:
    # 自动选模型(推荐先这样跑)
    python frame_stats.py stream.bin

    # 指定模型
    python frame_stats.py stream.bin --len-offset 0 --len-size 2 --endian le \
        --header-size 4 --cmd-offset 2 --cmd-size 2 --top 20

    # 只看前 5 帧
    python frame_stats.py stream.bin --samples 5

输出: 候选模型打分表 + 最优模型的帧数/长度分布/opcode 频次/样帧。
"""

from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

MAX_FRAME_DEFAULT = 65535


def load_bytes(path: Path) -> bytes:
    if str(path).endswith(".hex"):
        text = path.read_text(encoding="utf-8", errors="ignore")
        cleaned = "".join(ch for ch in text if ch in "0123456789abcdefABCDEF")
        return bytes.fromhex(cleaned)
    return path.read_bytes()


def read_len(buf: bytes, offset: int, size: int, endian: str) -> int:
    chunk = buf[offset:offset + size]
    if len(chunk) < size:
        raise ValueError("short read")
    return int.from_bytes(chunk, "little" if endian == "le" else "big")


def parse_stream(
    blob: bytes,
    *,
    len_offset: int,
    len_size: int,
    endian: str,
    includes_header: bool,
    max_frame: int,
) -> tuple[list[int], int]:
    """顺序切帧, 返回 (每帧长度列表, 切到第几字节)。"""
    lengths: list[int] = []
    pos = 0
    total = len(blob)
    while pos + len_offset + len_size <= total:
        raw = read_len(blob, pos + len_offset, len_size, endian)
        frame_len = raw if includes_header else raw + len_offset + len_size
        if frame_len <= len_offset + len_size or frame_len > max_frame:
            break
        if pos + frame_len > total:
            break
        lengths.append(frame_len)
        pos += frame_len
    return lengths, pos


def score(lengths: list[int], covered: int, total: int, header_hint: int) -> float:
    if not lengths:
        return 0.0
    coverage = covered / total if total else 0.0
    count = len(lengths)
    avg = sum(lengths) / count
    # 平均长度接近 header_hint * 4 ~ 512 区间最像真帧
    sanity = 1.0 if header_hint * 2 <= avg <= 4096 else 0.4
    return coverage * 100 + min(count, 500) * 0.1 + sanity


def detect(blob: bytes, max_frame: int, header_hint: int) -> tuple[list[dict], bool]:
    """返回 (候选模型, 是否存在同切法歧义)。"""
    results: list[dict] = []
    for len_size in (1, 2, 3, 4):
        for endian in ("le", "be"):
            for includes_header in (True, False):
                for len_offset in (0, 1, 2):
                    # 长度字段超出帧头就跳过
                    if len_offset + len_size > max(header_hint, 4):
                        continue
                    lengths, covered = parse_stream(
                        blob,
                        len_offset=len_offset,
                        len_size=len_size,
                        endian=endian,
                        includes_header=includes_header,
                        max_frame=max_frame,
                    )
                    if not lengths:
                        continue
                    results.append(
                        {
                            "len_offset": len_offset,
                            "len_size": len_size,
                            "endian": endian,
                            "includes_header": includes_header,
                            "frames": len(lengths),
                            "covered": covered,
                            "coverage": covered / len(blob) if blob else 0.0,
                            "avg": sum(lengths) / len(lengths),
                            "score": score(lengths, covered, len(blob), header_hint),
                            "lengths": tuple(lengths),
                        }
                    )
    results.sort(key=lambda item: item["score"], reverse=True)

    # 同一套切法可能被多个模型命中(小长度值时 1 字节与 2 字节字段不可区分):
    # 保留字段宽度更大的那个, 并标记歧义让用户确认。
    by_signature: dict[tuple[int, ...], list[dict]] = {}
    for item in results:
        by_signature.setdefault(item["lengths"], []).append(item)
    ambiguous = any(len(group) > 1 for group in by_signature.values())

    deduped: list[dict] = []
    for group in by_signature.values():
        group.sort(key=lambda item: (item["len_size"], item["endian"] == "le"), reverse=True)
        deduped.append(group[0])
    deduped.sort(key=lambda item: item["score"], reverse=True)
    return deduped, ambiguous


def opcode_stats(
    blob: bytes,
    lengths: list[int],
    *,
    cmd_offset: int,
    cmd_size: int,
    cmd_endian: str,
) -> dict[int, int]:
    stats: dict[int, int] = {}
    pos = 0
    for length in lengths:
        try:
            code = read_len(blob[pos:pos + length], cmd_offset, cmd_size, cmd_endian)
        except ValueError:
            break
        stats[code] = stats.get(code, 0) + 1
        pos += length
    return stats


def hexdump(data: bytes, limit: int = 64) -> str:
    chunk = data[:limit]
    text = " ".join(f"{b:02x}" for b in chunk)
    if len(data) > limit:
        text += " ..."
    return text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="裸流量切帧统计")
    parser.add_argument("file", help="裸字节流文件(.bin), 或 .hex 十六进制文本")
    parser.add_argument("--len-offset", type=int, default=None)
    parser.add_argument("--len-size", type=int, default=None)
    parser.add_argument("--endian", choices=["le", "be"], default=None)
    parser.add_argument("--includes-header", dest="includes_header", action="store_true", default=None)
    parser.add_argument("--excludes-header", dest="includes_header", action="store_false")
    parser.add_argument("--header-size", type=int, default=8, help="帧头字节数提示(默认 8)")
    parser.add_argument("--cmd-offset", type=int, default=None)
    parser.add_argument("--cmd-size", type=int, default=2)
    parser.add_argument("--cmd-endian", choices=["le", "be"], default="le")
    parser.add_argument("--max-frame", type=int, default=MAX_FRAME_DEFAULT)
    parser.add_argument("--top", type=int, default=20, help="输出前 N 个高频 opcode")
    parser.add_argument("--samples", type=int, default=10, help="输出前 N 帧 hex")
    args = parser.parse_args(argv)

    path = Path(args.file)
    if not path.is_file():
        print(f"文件不存在: {path}")
        return 1
    blob = load_bytes(path)
    if not blob:
        print("空文件")
        return 1

    printable = sum(1 for b in blob[:4096] if 32 <= b < 127) / min(len(blob), 4096)
    print(f"文件: {path}  大小: {len(blob)} 字节")
    if printable > 0.85:
        print("提示: 这段数据 85% 以上可打印, 不像二进制协议帧。先确认是不是 hexdump 文本或 HTTP 报文。")
    print()

    auto = args.len_size is None
    if auto:
        candidates, ambiguous = detect(blob, args.max_frame, args.header_size)
        if not candidates:
            print("没有找到任何能切出帧的长度模型。")
            print("下一步: 用 Wireshark 手工看前 64 字节, 找固定魔数或变长整数编码。")
            return 2
        print("候选模型(按得分排序, 前 8 个):")
        print(f"{'模型':<44}{'帧数':>8}{'覆盖率':>10}{'平均长度':>10}")
        for item in candidates[:8]:
            model = (
                f"len@off{item['len_offset']} size{item['len_size']} "
                f"{item['endian']} {'含头' if item['includes_header'] else '不含头'}"
            )
            print(
                f"{model:<44}{item['frames']:>8}{item['coverage'] * 100:>9.1f}%{item['avg']:>10.1f}"
            )
        best = candidates[0]
        print()
        print(
            f"选定: len_offset={best['len_offset']} len_size={best['len_size']} "
            f"endian={best['endian']} includes_header={best['includes_header']}"
        )
        if best["coverage"] < 0.999:
            print("警告: 覆盖率不足 100%, 末尾有切不动的字节。可能有加密段、压缩段或特殊帧。")
        if ambiguous:
            print(
                "提示: 多个模型切出了完全相同的帧边界(小长度值时字段宽度不可区分)。"
                "已按最大字段宽度选择; 若真实协议是更窄的字段, 用 --len-size 显式指定。"
            )
        lengths, _ = parse_stream(
            blob,
            len_offset=best["len_offset"],
            len_size=best["len_size"],
            endian=best["endian"],
            includes_header=best["includes_header"],
            max_frame=args.max_frame,
        )
        cmd_offset = args.cmd_offset if args.cmd_offset is not None else best["len_offset"] + best["len_size"]
    else:
        includes_header = args.includes_header if args.includes_header is not None else True
        lengths, covered = parse_stream(
            blob,
            len_offset=args.len_offset or 0,
            len_size=args.len_size,
            endian=args.endian or "le",
            includes_header=includes_header,
            max_frame=args.max_frame,
        )
        print(
            f"指定模型: len_offset={args.len_offset or 0} len_size={args.len_size} "
            f"endian={args.endian or 'le'} includes_header={includes_header}"
        )
        print(f"帧数: {len(lengths)}  覆盖: {covered}/{len(blob)} ({covered / len(blob) * 100:.1f}%)")
        cmd_offset = args.cmd_offset if args.cmd_offset is not None else (args.len_offset or 0) + args.len_size

    if not lengths:
        print("切出 0 帧, 模型不对。")
        return 2

    print()
    print("长度分布:")
    print(
        f"  最小 {min(lengths)} / P50 {int(statistics.median(lengths))} / "
        f"最大 {max(lengths)} / 平均 {sum(lengths) / len(lengths):.1f}"
    )

    stats = opcode_stats(
        blob,
        lengths,
        cmd_offset=cmd_offset,
        cmd_size=args.cmd_size,
        cmd_endian=args.cmd_endian,
    )
    if stats:
        print()
        print(f"opcode 频次(cmd_offset={cmd_offset} cmd_size={args.cmd_size}), 前 {args.top} 个:")
        for code, count in sorted(stats.items(), key=lambda kv: kv[1], reverse=True)[: args.top]:
            print(f"  0x{code:04x}  {count:>6} 次")
        print(f"  共 {len(stats)} 种 opcode")
    else:
        print()
        print("没有解析出 opcode, 用 --cmd-offset / --cmd-size 调整。")

    print()
    print(f"前 {args.samples} 帧:")
    pos = 0
    for index, length in enumerate(lengths[: args.samples]):
        print(f"  [{index:02d}] len={length:<6} {hexdump(blob[pos:pos + length])}")
        pos += length

    print()
    print("下一步: 把选定的模型写进 definitions/frames.yaml, 再跑 L2 帧切分回归。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
