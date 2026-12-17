"""PicBatch 命令行入口。"""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .core import (
    WATERMARK_POSITIONS,
    BatchResult,
    batch_compress,
    batch_convert,
    batch_watermark,
)

_FORMAT_CHOICES = ("jpg", "jpeg", "png", "webp", "bmp")


def format_size(num: int) -> str:
    """把字节数格式化为易读的大小，如 2.3 MB。"""
    size = float(num)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{int(size)} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def _quality(value: str) -> int:
    try:
        quality = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("质量必须是 1-100 的整数") from None
    if not 1 <= quality <= 100:
        raise argparse.ArgumentTypeError("质量必须在 1-100 之间")
    return quality


def _opacity(value: str) -> float:
    try:
        opacity = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError("不透明度必须是 0-1 之间的数字") from None
    if not 0 <= opacity <= 1:
        raise argparse.ArgumentTypeError("不透明度必须在 0-1 之间")
    return opacity


def _positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("必须是正整数") from None
    if number <= 0:
        raise argparse.ArgumentTypeError("必须是正整数")
    return number


def _print_report(result: BatchResult) -> int:
    """打印逐文件结果与汇总统计，返回退出码。"""
    if not result.results:
        print("没有找到可处理的图片文件。")
        return 1

    for item in result.results:
        name = item.src.name
        if item.ok:
            if item.original_size and item.output_size:
                change = (item.output_size - item.original_size) / item.original_size * 100
                trend = f"{change:+.0f}%"
            else:
                trend = "-"
            print(
                f"  {name}  {format_size(item.original_size)} -> "
                f"{format_size(item.output_size)}  ({trend})"
            )
        else:
            print(f"  {name}  失败: {item.error}")

    print()
    print(f"完成：成功 {result.ok_count} 个，失败 {result.failed_count} 个")
    if result.ok_count:
        saved = result.total_original - result.total_output
        summary = (
            f"总大小：{format_size(result.total_original)} -> "
            f"{format_size(result.total_output)}"
        )
        if saved >= 0:
            summary += f"，节省 {format_size(saved)}（{result.saved_percent:.0f}%）"
        else:
            summary += f"，增大 {format_size(-saved)}"
        print(summary)
    return 0 if result.failed_count == 0 else 1


def _cmd_compress(args: argparse.Namespace) -> int:
    result = batch_compress(
        args.input,
        args.output,
        quality=args.quality,
        max_width=args.max_width,
        max_height=args.max_height,
        target_format=args.format,
    )
    return _print_report(result)


def _cmd_convert(args: argparse.Namespace) -> int:
    result = batch_convert(
        args.input,
        args.output,
        target_format=args.format,
        quality=args.quality,
    )
    return _print_report(result)


def _cmd_watermark(args: argparse.Namespace) -> int:
    result = batch_watermark(
        args.input,
        args.output,
        text=args.text,
        position=args.position,
        opacity=args.opacity,
        font_size=args.font_size,
        color=args.color,
    )
    return _print_report(result)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="picbatch",
        description="PicBatch - 简单好用的图片批处理工具：批量压缩、格式转换、添加文字水印。",
    )
    parser.add_argument(
        "-V", "--version", action="version", version=f"%(prog)s {__version__}"
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    # compress --------------------------------------------------------------
    p = sub.add_parser("compress", help="批量压缩图片")
    p.add_argument("input", help="输入图片或目录（目录会递归处理）")
    p.add_argument("-o", "--output", default="output", help="输出目录（默认: output）")
    p.add_argument(
        "-q", "--quality", type=_quality, default=85,
        help="JPEG / WebP 压缩质量 1-100（默认: 85）",
    )
    p.add_argument("--max-width", type=_positive_int, default=None, help="最大宽度，超过则等比缩小")
    p.add_argument("--max-height", type=_positive_int, default=None, help="最大高度，超过则等比缩小")
    p.add_argument(
        "-f", "--format", default=None, choices=_FORMAT_CHOICES,
        help="强制输出格式（默认保持原格式）",
    )
    p.set_defaults(func=_cmd_compress)

    # convert ---------------------------------------------------------------
    p = sub.add_parser("convert", help="批量转换图片格式")
    p.add_argument("input", help="输入图片或目录（目录会递归处理）")
    p.add_argument("-o", "--output", default="output", help="输出目录（默认: output）")
    p.add_argument(
        "-f", "--format", required=True, choices=_FORMAT_CHOICES,
        help="目标格式",
    )
    p.add_argument(
        "-q", "--quality", type=_quality, default=90,
        help="JPEG / WebP 输出质量 1-100（默认: 90）",
    )
    p.set_defaults(func=_cmd_convert)

    # watermark -------------------------------------------------------------
    p = sub.add_parser("watermark", help="批量添加文字水印")
    p.add_argument("input", help="输入图片或目录（目录会递归处理）")
    p.add_argument("-o", "--output", default="output", help="输出目录（默认: output）")
    p.add_argument("-t", "--text", required=True, help="水印文字")
    p.add_argument(
        "-p", "--position", default="bottom-right", choices=WATERMARK_POSITIONS,
        help="水印位置（默认: bottom-right）",
    )
    p.add_argument(
        "--opacity", type=_opacity, default=0.35,
        help="不透明度 0-1（默认: 0.35）",
    )
    p.add_argument("--font-size", type=_positive_int, default=None, help="字号，像素（默认按图片尺寸自动计算）")
    p.add_argument("--color", default="#ffffff", help="文字颜色，十六进制（默认: #ffffff）")
    p.set_defaults(func=_cmd_watermark)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except FileNotFoundError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\n已取消。", file=sys.stderr)
        return 130
