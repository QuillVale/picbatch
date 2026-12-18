"""PicBatch 命令行入口。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__


def _ensure_utf8_output() -> None:
    """确保中文输出在任何控制台编码下都不崩溃。

    Windows 的默认代码页（如 cp1252 / GBK）可能无法编码中文描述与提示，
    这里把 stdout / stderr 重配置为 UTF-8，并用 replace 兜底极端字符。
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (ValueError, OSError, AttributeError):
            pass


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


def format_report(result: BatchResult) -> tuple[str, int]:
    """把批量处理结果格式化为文本，返回 (文本, 退出码)。"""
    if not result.results:
        return "没有找到可处理的图片文件。", 1

    lines: list[str] = []
    for item in result.results:
        name = item.src.name
        if item.ok:
            if item.original_size and item.output_size:
                change = (item.output_size - item.original_size) / item.original_size * 100
                trend = f"{change:+.0f}%"
            else:
                trend = "-"
            lines.append(
                f"  {name}  {format_size(item.original_size)} -> "
                f"{format_size(item.output_size)}  ({trend})"
            )
        else:
            lines.append(f"  {name}  失败: {item.error}")

    lines.append("")
    lines.append(f"完成：成功 {result.ok_count} 个，失败 {result.failed_count} 个")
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
        lines.append(summary)
    return "\n".join(lines), (0 if result.failed_count == 0 else 1)


def _print_report(result: BatchResult) -> int:
    """打印逐文件结果与汇总统计，返回退出码。"""
    text, code = format_report(result)
    print(text)
    return code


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


def format_rename_result(result) -> str:
    lines: list[str] = []
    for item in result.items:
        if not item.ok:
            lines.append(f"  {item.src.name}  失败: {item.error}")
        elif not item.changed:
            lines.append(f"  {item.src.name}  （未变化）")
        else:
            lines.append(f"  {item.src.name} -> {item.dst.name}")
    lines.append("")
    prefix = "[预览] " if result.dry_run else ""
    lines.append(
        f"{prefix}完成：重命名 {result.renamed_count} 个，"
        f"未变化 {result.unchanged_count} 个，失败 {result.failed_count} 个"
    )
    return "\n".join(lines)


def _print_rename_result(result) -> None:
    print(format_rename_result(result))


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
    _print_rename_result(result)
    return 0 if result.failed_count == 0 else 1


def format_info(input_path: str) -> tuple[str, int]:
    """把图片信息格式化为文本，返回 (文本, 退出码)。"""
    infos = inspect_images(input_path)
    if not infos:
        return "没有找到可处理的图片文件。", 1
    path = Path(input_path)
    base = path if path.is_dir() else path.parent
    lines: list[str] = []
    for info in infos:
        rel = info.path.relative_to(base)
        if info.ok:
            lines.append(
                f"  {rel}  {info.format}  {info.width}x{info.height}  "
                f"{format_size(info.size)}"
            )
        else:
            lines.append(f"  {rel}  失败: {info.error}")
    total = sum(i.size for i in infos if i.ok)
    failed = sum(1 for i in infos if not i.ok)
    suffix = f"（失败 {failed} 张）" if failed else ""
    lines.append("")
    lines.append(f"共 {len(infos)} 张图片{suffix}，总大小 {format_size(total)}")
    return "\n".join(lines), (0 if failed == 0 else 1)


def _print_info(input_path: str) -> int:
    text, code = format_info(input_path)
    print(text)
    return code


def _cmd_info(args: argparse.Namespace) -> int:
    return _print_info(args.input)


def format_collage_result(result, columns: int) -> str:
    cols = min(columns, result.used)
    rows = (result.used + columns - 1) // columns
    skipped = f"，跳过 {result.skipped} 张无法识别的图片" if result.skipped else ""
    return f"已生成拼图: {result.output}（{cols}x{rows}，共 {result.used} 张{skipped}）"


def _print_collage_result(result, columns: int) -> None:
    print(format_collage_result(result, columns))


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
    _print_collage_result(result, args.columns)
    return 0


def _cmd_gui(args: argparse.Namespace) -> int:
    try:
        from .gui import main as gui_main
    except ImportError:
        print(
            "错误：无法启动图形界面（缺少 PySide6）。请先安装：pip install PySide6-Essentials",
            file=sys.stderr,
        )
        return 2
    return gui_main()


def _cmd_serve(args: argparse.Namespace) -> int:
    from .webapp import serve

    return serve(host=args.host, port=args.port, open_browser=not args.no_browser)


# ---------------------------------------------------------------------------
# 交互式菜单（无参数启动 / 双击 exe 时进入）
# ---------------------------------------------------------------------------


def _ask(prompt: str, default: str | None = None) -> str:
    suffix = f"（默认 {default}）" if default is not None else ""
    value = input(f"  {prompt}{suffix}: ").strip()
    if not value and default is not None:
        return default
    return value


def _ask_int(
    prompt: str,
    default: int | None = None,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int | None:
    while True:
        raw = _ask(prompt, str(default) if default is not None else None)
        if raw == "":
            return default
        try:
            value = int(raw)
        except ValueError:
            print("  请输入整数。")
            continue
        if minimum is not None and value < minimum:
            print(f"  不能小于 {minimum}。")
            continue
        if maximum is not None and value > maximum:
            print(f"  不能大于 {maximum}。")
            continue
        return value


def _interactive_compress() -> None:
    src = _ask("输入图片或文件夹路径")
    if not src:
        print("  已取消。")
        return
    out = _ask("输出目录", "output")
    quality = _ask_int("压缩质量 1-100", 85, 1, 100)
    max_width = _ask_int("最大宽度（留空不限制）", None, 1)
    max_height = _ask_int("最大高度（留空不限制）", None, 1)
    result = batch_compress(
        src, out, quality=quality, max_width=max_width, max_height=max_height
    )
    _print_report(result)


def _interactive_convert() -> None:
    src = _ask("输入图片或文件夹路径")
    if not src:
        print("  已取消。")
        return
    out = _ask("输出目录", "output")
    fmt = _ask("目标格式 jpg/png/webp/bmp", "webp").lower()
    quality = _ask_int("输出质量 1-100", 90, 1, 100)
    result = batch_convert(src, out, target_format=fmt, quality=quality)
    _print_report(result)


def _interactive_watermark() -> None:
    src = _ask("输入图片或文件夹路径")
    if not src:
        print("  已取消。")
        return
    out = _ask("输出目录", "output")
    text = _ask("水印文字")
    if not text:
        print("  已取消（水印文字不能为空）。")
        return
    position = _ask(
        "水印位置 top-left/top-center/top-right/center/bottom-left/bottom-center/bottom-right",
        "bottom-right",
    )
    opacity_raw = _ask("不透明度 0-1", "0.35")
    try:
        opacity = float(opacity_raw)
    except ValueError:
        print("  不透明度必须是数字，已取消。")
        return
    font_size = _ask_int("字号（留空自动）", None, 1)
    color = _ask("文字颜色", "#ffffff")
    result = batch_watermark(
        src,
        out,
        text=text,
        position=position,
        opacity=opacity,
        font_size=font_size,
        color=color,
    )
    _print_report(result)


def _interactive_resize() -> None:
    src = _ask("输入图片或文件夹路径")
    if not src:
        print("  已取消。")
        return
    out = _ask("输出目录", "output")
    width = _ask_int("目标宽度（留空不指定）", None, 1)
    height = _ask_int("目标高度（留空不指定）", None, 1)
    if width is None and height is None:
        print("  宽度和高度至少填一个，已取消。")
        return
    fit = _ask("适配方式 cover 填满裁剪 / contain 完整放入 / stretch 拉伸", "cover")
    result = batch_resize(src, out, width=width, height=height, fit=fit)
    _print_report(result)


def _interactive_rename() -> None:
    src = _ask("输入图片或文件夹路径（原地重命名）")
    if not src:
        print("  已取消。")
        return
    pattern = _ask("命名模板，可用占位符 {index} {name} {date}", "image_{index:03d}")
    preview = batch_rename(src, pattern=pattern, dry_run=True)
    if not preview.items:
        print("  没有找到可处理的图片文件。")
        return
    print("  预览（未实际重命名）：")
    _print_rename_result(preview)
    confirm = _ask("确认执行重命名？(y/N)", "N")
    if confirm.lower() != "y":
        print("  已取消。")
        return
    result = batch_rename(src, pattern=pattern)
    _print_rename_result(result)


def _interactive_info() -> None:
    src = _ask("输入图片或文件夹路径")
    if not src:
        print("  已取消。")
        return
    _print_info(src)


def _interactive_collage() -> None:
    src = _ask("输入图片或文件夹路径")
    if not src:
        print("  已取消。")
        return
    out = _ask("输出文件路径", "collage.jpg")
    columns = _ask_int("每行图片数", 3, 1)
    cell = _ask_int("每格边长（像素）", 400, 1)
    gap = _ask_int("格子间距（像素）", 0, 0)
    result = make_collage(src, out, columns=columns, cell_size=cell, gap=gap)
    _print_collage_result(result, columns)


_MENU = [
    ("1", "压缩图片", _interactive_compress),
    ("2", "转换格式", _interactive_convert),
    ("3", "添加水印", _interactive_watermark),
    ("4", "缩放 / 裁剪", _interactive_resize),
    ("5", "重命名", _interactive_rename),
    ("6", "查看图片信息", _interactive_info),
    ("7", "拼图（九宫格）", _interactive_collage),
]


def run_interactive() -> int:
    """无参数启动（双击 exe）时进入的交互式菜单。"""
    print()
    print(f"  PicBatch 图片批处理工具 v{__version__}")
    print("  " + "-" * 40)
    while True:
        print()
        for key, label, _ in _MENU:
            print(f"  {key}. {label}")
        print("  0. 退出")
        print()
        try:
            choice = input("  请输入功能编号: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if choice in ("0", "q", "Q", "exit", "quit"):
            print("  再见！")
            return 0
        action = next((fn for key, _, fn in _MENU if key == choice), None)
        if action is None:
            print("  无效的编号，请重新输入。")
            continue
        try:
            action()
        except (FileNotFoundError, ValueError, OSError) as exc:
            print(f"  错误：{exc}")
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        try:
            input("\n  按回车键返回主菜单...")
        except (EOFError, KeyboardInterrupt):
            print()
            return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="picbatch",
        description="PicBatch - 简单好用的图片批处理工具：压缩、格式转换、水印、缩放裁剪、重命名、拼图。",
        epilog="不带参数运行（或双击 picbatch.exe）会进入交互式菜单，按提示操作即可。",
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

    # gui -------------------------------------------------------------------
    p = sub.add_parser("gui", help="打开图形界面（需要安装 PySide6）")
    p.set_defaults(func=_cmd_gui)

    # serve -----------------------------------------------------------------
    p = sub.add_parser("serve", help="启动移动端网页服务（手机浏览器访问）")
    p.add_argument("--host", default="0.0.0.0", help="监听地址（默认: 0.0.0.0，局域网可访问）")
    p.add_argument("--port", type=_positive_int, default=8765, help="端口（默认: 8765）")
    p.add_argument("--no-browser", action="store_true", help="启动后不自动打开浏览器")
    p.set_defaults(func=_cmd_serve)

    return parser


def main(argv: list[str] | None = None) -> int:
    _ensure_utf8_output()
    # 无参数且在终端里运行（包括双击控制台版 exe）时优先打开图形界面；
    # 环境里没有 PySide6 时退回交互式文字菜单；管道 / 脚本环境仍走标准命令行解析。
    if argv is None and len(sys.argv) == 1:
        try:
            interactive = sys.stdin is not None and sys.stdin.isatty()
        except (AttributeError, ValueError):
            interactive = False
        if interactive:
            try:
                from .gui import main as gui_main
            except ImportError:
                return run_interactive()
            return gui_main()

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
