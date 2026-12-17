"""PicBatch 命令行入口。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .core import (
    WATERMARK_POSITIONS,
    BatchResult,
    batch_compress,
    batch_convert,
    batch_rename,
    batch_resize,
    batch_watermark,
    inspect_images,
    make_collage,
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


def _non_negative_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("必须是非负整数") from None
    if number < 0:
        raise argparse.ArgumentTypeError("必须是非负整数")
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


def _cmd_resize(args: argparse.Namespace) -> int:
    if args.width is None and args.height is None:
        print("错误：--width 和 --height 至少指定一个", file=sys.stderr)
        return 2
    result = batch_resize(
        args.input,
        args.output,
        width=args.width,
        height=args.height,
        fit=args.fit,
        quality=args.quality,
    )
    return _print_report(result)


def _cmd_rename(args: argparse.Namespace) -> int:
    result = batch_rename(
        args.input,
        pattern=args.pattern,
        start=args.start,
        sort=args.sort,
        dry_run=args.dry_run,
    )
    if not result.items:
        print("没有找到可处理的图片文件。")
        return 1
    if result.dry_run:
        print("预览模式（未实际重命名）：")
    for item in result.items:
        if not item.ok:
            print(f"  {item.src.name}  失败: {item.error}")
        elif not item.changed:
            print(f"  {item.src.name}  （未变化）")
        else:
            print(f"  {item.src.name} -> {item.dst.name}")
    print()
    prefix = "[预览] " if result.dry_run else ""
    print(
        f"{prefix}完成：重命名 {result.renamed_count} 个，"
        f"未变化 {result.unchanged_count} 个，失败 {result.failed_count} 个"
    )
    return 0 if result.failed_count == 0 else 1


def _cmd_info(args: argparse.Namespace) -> int:
    infos = inspect_images(args.input)
    if not infos:
        print("没有找到可处理的图片文件。")
        return 1
    input_path = Path(args.input)
    base = input_path if input_path.is_dir() else input_path.parent
    for info in infos:
        rel = info.path.relative_to(base)
        if info.ok:
            print(
                f"  {rel}  {info.format}  {info.width}x{info.height}  "
                f"{format_size(info.size)}"
            )
        else:
            print(f"  {rel}  失败: {info.error}")
    total = sum(i.size for i in infos if i.ok)
    failed = sum(1 for i in infos if not i.ok)
    suffix = f"（失败 {failed} 张）" if failed else ""
    print()
    print(f"共 {len(infos)} 张图片{suffix}，总大小 {format_size(total)}")
    return 0 if failed == 0 else 1


def _cmd_collage(args: argparse.Namespace) -> int:
    result = make_collage(
        args.input,
        args.output,
        columns=args.columns,
        cell_size=args.cell_size,
        gap=args.gap,
        background=args.background,
        quality=args.quality,
    )
    cols = min(args.columns, result.used)
    rows = (result.used + args.columns - 1) // args.columns
    skipped = f"，跳过 {result.skipped} 张无法识别的图片" if result.skipped else ""
    print(f"已生成拼图: {result.output}（{cols}x{rows}，共 {result.used} 张{skipped}）")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="picbatch",
        description="PicBatch - 简单好用的图片批处理工具：压缩、格式转换、水印、缩放裁剪、重命名、拼图。",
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

    # resize ----------------------------------------------------------------
    p = sub.add_parser("resize", help="批量缩放 / 裁剪图片")
    p.add_argument("input", help="输入图片或目录（目录会递归处理）")
    p.add_argument("-o", "--output", default="output", help="输出目录（默认: output）")
    p.add_argument("--width", type=_positive_int, default=None, help="目标宽度（像素）")
    p.add_argument("--height", type=_positive_int, default=None, help="目标高度（像素）")
    p.add_argument(
        "--fit", default="cover", choices=["cover", "contain", "stretch"],
        help="同时指定宽高时的适配方式：cover 填满并居中裁剪，contain 完整放进目标框，stretch 直接拉伸（默认: cover）",
    )
    p.add_argument(
        "-q", "--quality", type=_quality, default=88,
        help="JPEG / WebP 输出质量 1-100（默认: 88）",
    )
    p.set_defaults(func=_cmd_resize)

    # rename ----------------------------------------------------------------
    p = sub.add_parser("rename", help="批量重命名图片（原地重命名，支持模板）")
    p.add_argument("input", help="输入图片或目录（目录会递归处理，每个目录分别编号）")
    p.add_argument(
        "--pattern", default="image_{index:03d}",
        help="命名模板，可用占位符：{index} 序号、{name} 原文件名、{date} 日期（默认: image_{index:03d}）",
    )
    p.add_argument("--start", type=_non_negative_int, default=1, help="起始序号（默认: 1）")
    p.add_argument(
        "--sort", default="name", choices=["name", "date", "size"],
        help="排序方式：name 文件名，date 日期，size 大小（默认: name）",
    )
    p.add_argument("--dry-run", action="store_true", help="只预览，不实际重命名")
    p.set_defaults(func=_cmd_rename)

    # info ------------------------------------------------------------------
    p = sub.add_parser("info", help="查看图片信息（格式、尺寸、大小）")
    p.add_argument("input", help="输入图片或目录（目录会递归处理）")
    p.set_defaults(func=_cmd_info)

    # collage ---------------------------------------------------------------
    p = sub.add_parser("collage", help="把多张图片拼成一张（九宫格等）")
    p.add_argument("input", help="输入图片或目录（目录会递归处理）")
    p.add_argument("-o", "--output", default="collage.jpg", help="输出文件路径（默认: collage.jpg）")
    p.add_argument("--columns", type=_positive_int, default=3, help="每行图片数（默认: 3）")
    p.add_argument("--cell-size", type=_positive_int, default=400, help="每格边长像素（默认: 400）")
    p.add_argument("--gap", type=_non_negative_int, default=0, help="格子间距像素（默认: 0）")
    p.add_argument("--background", default="#ffffff", help="背景色，十六进制（默认: #ffffff）")
    p.add_argument(
        "-q", "--quality", type=_quality, default=90,
        help="JPEG / WebP 输出质量 1-100（默认: 90）",
    )
    p.set_defaults(func=_cmd_collage)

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
