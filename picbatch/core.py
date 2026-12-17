"""PicBatch 核心处理逻辑：压缩、格式转换、文字水印与批量调度。"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from pathlib import Path
from typing import Callable, Optional

from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError

# 支持处理的图片扩展名（小写）
SUPPORTED_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".bmp",
    ".gif",
    ".tif",
    ".tiff",
}

# 扩展名 -> Pillow 保存格式名
_PILLOW_FORMATS = {
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".png": "PNG",
    ".webp": "WEBP",
    ".bmp": "BMP",
    ".gif": "GIF",
    ".tif": "TIFF",
    ".tiff": "TIFF",
}

# 水印位置：垂直-水平，或 center
WATERMARK_POSITIONS = (
    "top-left",
    "top-center",
    "top-right",
    "center",
    "bottom-left",
    "bottom-center",
    "bottom-right",
)

# 常见系统中文字体候选（按优先级）
_FONT_CANDIDATES = (
    # Windows
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/simsun.ttc",
    # macOS
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
    # Linux
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)

# 单文件处理函数签名：transform(src, dst)
Transform = Callable[[Path, Path], None]


# ---------------------------------------------------------------------------
# 内部工具
# ---------------------------------------------------------------------------


def _open_image(path: Path) -> Image.Image:
    """打开图片并按 EXIF 方向信息摆正（手机照片常见旋转问题）。"""
    img = Image.open(path)
    img.load()
    return ImageOps.exif_transpose(img)


def _has_alpha(img: Image.Image) -> bool:
    """判断图片是否带透明通道。"""
    return img.mode in ("RGBA", "LA", "PA") or (
        img.mode == "P" and "transparency" in img.info
    )


def _to_rgb_white(img: Image.Image) -> Image.Image:
    """转为 RGB；带透明通道的图贴到白色背景上，避免转 JPEG 时发黑。"""
    if _has_alpha(img):
        rgba = img.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.split()[3])
        return background
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


def _save_image(img: Image.Image, dst: Path, quality: int = 85) -> None:
    """按目标扩展名保存图片，自动处理透明通道与各格式的保存参数。"""
    fmt = _PILLOW_FORMATS.get(dst.suffix.lower())
    if fmt is None:
        raise ValueError(f"不支持的输出格式: {dst.suffix}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "JPEG":
        _to_rgb_white(img).save(dst, format="JPEG", quality=quality, optimize=True)
    elif fmt == "WEBP":
        img.save(dst, format="WEBP", quality=quality, method=4)
    elif fmt == "PNG":
        img.save(dst, format="PNG", optimize=True)
    else:
        img.save(dst, format=fmt)


def find_font_path() -> Optional[str]:
    """查找系统中可用的中文字体文件，找不到返回 None。"""
    for candidate in _FONT_CANDIDATES:
        if os.path.exists(candidate):
            return candidate
    return None


def _load_font(size: int) -> ImageFont.ImageFont:
    """加载指定字号的中文字体，找不到时退回 Pillow 内置字体。"""
    path = find_font_path()
    if path:
        return ImageFont.truetype(path, size)
    return ImageFont.load_default(size)


def parse_color(value: str) -> tuple[int, int, int]:
    """把十六进制颜色（#fff 或 #ffffff）解析为 (r, g, b)。"""
    text = value.strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) != 6:
        raise ValueError(f"无效的颜色值: {value!r}，示例: #ffffff 或 #fff")
    try:
        return tuple(int(text[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        raise ValueError(f"无效的颜色值: {value!r}，示例: #ffffff 或 #fff") from None


# ---------------------------------------------------------------------------
# 单文件处理
# ---------------------------------------------------------------------------


def compress_image(
    src: Path | str,
    dst: Path | str,
    quality: int = 85,
    max_width: Optional[int] = None,
    max_height: Optional[int] = None,
) -> None:
    """压缩单张图片。

    Args:
        src: 源图片路径。
        dst: 输出图片路径（扩展名决定输出格式）。
        quality: JPEG / WebP 压缩质量（1-100）。
        max_width: 最大宽度（像素），超过则等比缩小。
        max_height: 最大高度（像素），超过则等比缩小。
    """
    img = _open_image(Path(src))
    if max_width or max_height:
        img.thumbnail(
            (max_width or img.width, max_height or img.height),
            Image.Resampling.LANCZOS,
        )
    _save_image(img, Path(dst), quality=quality)


def convert_image(src: Path | str, dst: Path | str, quality: int = 90) -> None:
    """转换单张图片的格式（由 dst 的扩展名决定目标格式）。"""
    img = _open_image(Path(src))
    _save_image(img, Path(dst), quality=quality)


def add_watermark(
    src: Path | str,
    dst: Path | str,
    text: str,
    position: str = "bottom-right",
    opacity: float = 0.35,
    font_size: Optional[int] = None,
    color: str = "#ffffff",
    quality: int = 88,
) -> None:
    """给单张图片添加文字水印。

    Args:
        src: 源图片路径。
        dst: 输出图片路径（扩展名决定输出格式）。
        text: 水印文字。
        position: 水印位置，见 WATERMARK_POSITIONS。
        opacity: 不透明度（0-1）。
        font_size: 字号（像素）；为 None 时按图片尺寸自动计算。
        color: 文字颜色，十六进制字符串。
        quality: 输出为 JPEG / WebP 时的质量。
    """
    if not text:
        raise ValueError("水印文字不能为空")
    if position not in WATERMARK_POSITIONS:
        raise ValueError(
            f"无效的水印位置: {position!r}，可选: {', '.join(WATERMARK_POSITIONS)}"
        )
    if not 0 <= opacity <= 1:
        raise ValueError("opacity 必须在 0-1 之间")

    img = _open_image(Path(src)).convert("RGBA")
    width, height = img.size
    size = int(font_size) if font_size else max(16, int(min(width, height) * 0.05))
    r, g, b = parse_color(color)
    alpha = round(opacity * 255)

    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # 计算字号与文字尺寸；文字比图片还宽时自动缩小字号，避免被裁切
    while True:
        font = _load_font(size)
        stroke_width = max(1, size // 16)
        margin = max(8, size // 2)
        bbox = draw.textbbox((0, 0), text, font=font, stroke_width=stroke_width)
        text_w, text_h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        if text_w <= width - margin * 2 or size <= 6:
            break
        size = max(6, int(size * 0.85))

    parts = position.split("-")
    vertical = parts[0] if len(parts) == 2 else "center"
    horizontal = parts[1] if len(parts) == 2 else "center"

    if horizontal == "left":
        x = margin
    elif horizontal == "right":
        x = width - text_w - margin
    else:
        x = (width - text_w) // 2

    if vertical == "top":
        y = margin
    elif vertical == "bottom":
        y = height - text_h - margin
    else:
        y = (height - text_h) // 2

    draw.text(
        (x - bbox[0], y - bbox[1]),
        text,
        font=font,
        fill=(r, g, b, alpha),
        stroke_width=stroke_width,
        stroke_fill=(0, 0, 0, alpha),
    )
    result = Image.alpha_composite(img, overlay)
    _save_image(result, Path(dst), quality=quality)


# ---------------------------------------------------------------------------
# 批量处理
# ---------------------------------------------------------------------------


def iter_images(path: Path | str) -> list[Path]:
    """收集待处理的图片文件：输入为文件时返回其本身，为目录时递归收集。"""
    path = Path(path)
    if path.is_file():
        return [path] if path.suffix.lower() in SUPPORTED_EXTENSIONS else []
    if not path.is_dir():
        return []
    return [
        p
        for p in sorted(path.rglob("*"))
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    ]


@dataclass
class FileResult:
    """单个文件的处理结果。"""

    src: Path
    dst: Path
    original_size: int
    output_size: int = 0
    ok: bool = True
    error: str = ""


@dataclass
class BatchResult:
    """一批文件的处理结果与汇总统计。"""

    results: list[FileResult]

    @property
    def ok_count(self) -> int:
        return sum(1 for r in self.results if r.ok)

    @property
    def failed_count(self) -> int:
        return sum(1 for r in self.results if not r.ok)

    @property
    def total_original(self) -> int:
        return sum(r.original_size for r in self.results if r.ok)

    @property
    def total_output(self) -> int:
        return sum(r.output_size for r in self.results if r.ok)

    @property
    def saved_percent(self) -> float:
        """输出相对输入节省的空间百分比（负数表示变大了）。"""
        if not self.total_original:
            return 0.0
        return (self.total_original - self.total_output) / self.total_original * 100


def batch_process(
    input_path: Path | str,
    output_dir: Path | str,
    transform: Transform,
    target_format: Optional[str] = None,
) -> BatchResult:
    """对输入文件/目录批量执行 transform(src, dst)，保留相对目录结构。

    单个文件失败不会中断整批处理，错误会记录在返回结果中。
    """
    input_path = Path(input_path)
    output_dir = Path(output_dir)
    if not input_path.exists():
        raise FileNotFoundError(f"输入路径不存在: {input_path}")

    files = iter_images(input_path)
    base = input_path if input_path.is_dir() else input_path.parent
    out_resolved = output_dir.resolve()

    results: list[FileResult] = []
    for src in files:
        # 跳过位于输出目录内的文件，避免重复处理
        if out_resolved in src.resolve().parents:
            continue

        dst = output_dir / src.relative_to(base)
        if target_format:
            dst = dst.with_suffix("." + target_format.lstrip(".").lower())

        original_size = src.stat().st_size
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            transform(src, dst)
            results.append(
                FileResult(src, dst, original_size, dst.stat().st_size)
            )
        except UnidentifiedImageError:
            results.append(
                FileResult(
                    src, dst, original_size, 0,
                    ok=False, error="无法识别的图片文件（可能已损坏）",
                )
            )
        except Exception as exc:  # noqa: BLE001 - 单个文件失败不中断批处理
            results.append(
                FileResult(src, dst, original_size, 0, ok=False, error=str(exc))
            )
    return BatchResult(results)


def batch_compress(
    input_path: Path | str,
    output_dir: Path | str,
    quality: int = 85,
    max_width: Optional[int] = None,
    max_height: Optional[int] = None,
    target_format: Optional[str] = None,
) -> BatchResult:
    """批量压缩图片。"""
    return batch_process(
        input_path,
        output_dir,
        partial(
            compress_image,
            quality=quality,
            max_width=max_width,
            max_height=max_height,
        ),
        target_format=target_format,
    )


def batch_convert(
    input_path: Path | str,
    output_dir: Path | str,
    target_format: str,
    quality: int = 90,
) -> BatchResult:
    """批量转换图片格式。"""
    return batch_process(
        input_path,
        output_dir,
        partial(convert_image, quality=quality),
        target_format=target_format,
    )


def batch_watermark(
    input_path: Path | str,
    output_dir: Path | str,
    text: str,
    position: str = "bottom-right",
    opacity: float = 0.35,
    font_size: Optional[int] = None,
    color: str = "#ffffff",
    quality: int = 88,
) -> BatchResult:
    """批量添加文字水印。"""
    return batch_process(
        input_path,
        output_dir,
        partial(
            add_watermark,
            text=text,
            position=position,
            opacity=opacity,
            font_size=font_size,
            color=color,
            quality=quality,
        ),
    )


# ---------------------------------------------------------------------------
# 缩放 / 裁剪
# ---------------------------------------------------------------------------

FIT_MODES = ("cover", "contain", "stretch")


def resize_image(
    src: Path | str,
    dst: Path | str,
    width: Optional[int] = None,
    height: Optional[int] = None,
    fit: str = "cover",
    quality: int = 88,
) -> None:
    """缩放或裁剪单张图片。

    只指定 width 或 height 时按原比例缩放；同时指定时按 fit 方式处理：
    cover 等比缩放填满后居中裁剪，contain 等比缩放完整放进目标框，stretch 直接拉伸。
    """
    if width is None and height is None:
        raise ValueError("width 和 height 至少指定一个")
    if fit not in FIT_MODES:
        raise ValueError(f"无效的适配方式: {fit!r}，可选: {', '.join(FIT_MODES)}")
    if width is not None and width <= 0:
        raise ValueError("width 必须大于 0")
    if height is not None and height <= 0:
        raise ValueError("height 必须大于 0")

    img = _open_image(Path(src))
    w, h = img.size

    if width is None:
        assert height is not None
        width = max(1, round(w * height / h))
    if height is None:
        height = max(1, round(h * width / w))

    if fit == "stretch":
        out = img.resize((width, height), Image.Resampling.LANCZOS)
    elif fit == "contain":
        scale = min(width / w, height / h)
        out = img.resize(
            (max(1, round(w * scale)), max(1, round(h * scale))),
            Image.Resampling.LANCZOS,
        )
    else:  # cover：等比放大到能填满目标框，再多出的部分居中裁掉
        scale = max(width / w, height / h)
        new_w, new_h = max(width, round(w * scale)), max(height, round(h * scale))
        resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        left, top = (new_w - width) // 2, (new_h - height) // 2
        out = resized.crop((left, top, left + width, top + height))

    _save_image(out, Path(dst), quality=quality)


def batch_resize(
    input_path: Path | str,
    output_dir: Path | str,
    width: Optional[int] = None,
    height: Optional[int] = None,
    fit: str = "cover",
    quality: int = 88,
) -> BatchResult:
    """批量缩放 / 裁剪图片。"""
    return batch_process(
        input_path,
        output_dir,
        partial(resize_image, width=width, height=height, fit=fit, quality=quality),
    )


# ---------------------------------------------------------------------------
# 批量重命名
# ---------------------------------------------------------------------------

_INVALID_NAME_CHARS = set('<>:"/\\|?*')


@dataclass
class RenameItem:
    """单个文件的重命名结果。"""

    src: Path
    dst: Path
    ok: bool = True
    changed: bool = True
    error: str = ""


@dataclass
class RenameResult:
    """一批文件的重命名结果。"""

    items: list[RenameItem]
    dry_run: bool = False

    @property
    def renamed_count(self) -> int:
        return sum(1 for i in self.items if i.ok and i.changed)

    @property
    def unchanged_count(self) -> int:
        return sum(1 for i in self.items if i.ok and not i.changed)

    @property
    def failed_count(self) -> int:
        return sum(1 for i in self.items if not i.ok)


def _file_date(path: Path) -> str:
    """取图片日期（优先 EXIF 拍摄时间，取不到用文件修改时间），格式 YYYYMMDD。"""
    try:
        with Image.open(path) as img:
            exif = img.getexif()
            raw = exif.get(306)  # DateTime
            try:
                raw = exif.get_ifd(0x8769).get(36867) or raw  # DateTimeOriginal
            except Exception:  # noqa: BLE001
                pass
            if raw:
                date_part = str(raw).split(" ")[0].replace(":", "").strip()
                if len(date_part) == 8 and date_part.isdigit():
                    return date_part
    except Exception:  # noqa: BLE001 - 读不到 EXIF 时退回文件时间
        pass
    try:
        return datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y%m%d")
    except OSError:
        return "00000000"


def _apply_renames(pairs: list[tuple[Path, Path]]) -> dict[Path, str]:
    """两阶段重命名，避免同名互换时互相覆盖。返回 {src: 错误信息}。"""
    errors: dict[Path, str] = {}
    staged: list[tuple[Path, Path, Path]] = []  # (tmp, src, dst)

    # 阶段 1：原文件全部先改成临时名
    for i, (src, dst) in enumerate(pairs):
        tmp = src.with_name(f".picbatch_tmp_{i}_{src.name}")
        n = 0
        while tmp.exists():
            n += 1
            tmp = src.with_name(f".picbatch_tmp_{i}_{n}_{src.name}")
        try:
            src.rename(tmp)
        except OSError as exc:
            errors[src] = str(exc)
            # 恢复已暂存的文件，整组放弃，避免留下半成品
            for t, s, _ in staged:
                try:
                    t.rename(s)
                except OSError:
                    pass
            for s, _ in pairs:
                errors.setdefault(s, f"同批次其他文件重命名失败，已取消: {exc}")
            return errors
        staged.append((tmp, src, dst))

    # 阶段 2：临时名改成最终名
    for tmp, src, dst in staged:
        try:
            tmp.rename(dst)
        except OSError as exc:
            errors[src] = str(exc)
            try:
                tmp.rename(src)
            except OSError:
                errors[src] += f"（文件暂存于 {tmp.name}，请手动恢复）"
    return errors


def batch_rename(
    input_path: Path | str,
    pattern: str = "image_{index:03d}",
    start: int = 1,
    sort: str = "name",
    dry_run: bool = False,
) -> RenameResult:
    """批量重命名图片（原地重命名，每个目录分别编号）。

    模板占位符：{index} 序号、{name} 原文件名（不含扩展名）、{date} 日期（YYYYMMDD）。
    """
    input_path = Path(input_path)
    if not input_path.exists():
        raise FileNotFoundError(f"输入路径不存在: {input_path}")
    if sort not in ("name", "date", "size"):
        raise ValueError(f"无效的排序方式: {sort!r}，可选: name, date, size")
    if start < 0:
        raise ValueError("start 不能为负数")

    files = iter_images(input_path)
    groups: dict[Path, list[Path]] = {}
    for path in files:
        groups.setdefault(path.parent, []).append(path)

    items: list[RenameItem] = []
    for directory in sorted(groups):
        paths = groups[directory]
        if sort == "name":
            paths.sort(key=lambda p: p.name.lower())
        elif sort == "size":
            paths.sort(key=lambda p: (p.stat().st_size, p.name.lower()))
        else:
            paths.sort(key=lambda p: (_file_date(p), p.name.lower()))

        # 1) 按模板生成原始目标名
        plan: list[tuple[Path, Optional[Path], str]] = []
        for i, src in enumerate(paths):
            date = _file_date(src) if "{date}" in pattern else ""
            try:
                stem = pattern.format(index=start + i, name=src.stem, date=date)
            except (KeyError, IndexError, ValueError) as exc:
                plan.append((src, None, f"无效的命名模板: {exc}"))
                continue
            stem = stem.strip()
            if not stem or any(ch in _INVALID_NAME_CHARS for ch in stem):
                plan.append((src, None, "命名模板生成了空文件名或包含非法字符"))
                continue
            plan.append((src, src.with_name(stem + src.suffix), ""))

        # 2) 处理冲突：保持不变的、已分配的、以及目录里不参与重命名的已有文件
        staying = {src.resolve() for src, raw, err in plan if not err and raw == src}
        group_srcs = {p.resolve() for p in paths}
        taken: set[Path] = set(staying)
        resolved: list[tuple[Path, Optional[Path], str]] = []
        for src, raw, err in plan:
            if err or raw is None:
                resolved.append((src, None, err))
                continue
            if raw == src:
                resolved.append((src, raw, ""))
                continue
            candidate = raw
            n = 1
            while True:
                c_res = candidate.resolve()
                conflict = c_res in taken
                if not conflict and candidate.exists():
                    # 已存在的文件：若它在本批中会被移走，则不算冲突
                    conflict = c_res not in group_srcs or c_res in staying
                if not conflict:
                    break
                candidate = raw.with_name(f"{raw.stem}-{n}{raw.suffix}")
                n += 1
            taken.add(candidate.resolve())
            resolved.append((src, candidate, ""))

        # 3) 执行（两阶段，先临时名再最终名）
        pairs = [
            (src, dst)
            for src, dst, err in resolved
            if not err and dst is not None and dst != src
        ]
        errors: dict[Path, str] = {}
        if not dry_run and pairs:
            errors = _apply_renames(pairs)

        for src, dst, err in resolved:
            if err or dst is None:
                items.append(RenameItem(src, src, ok=False, error=err or "未知错误"))
            elif dst == src:
                items.append(RenameItem(src, dst, changed=False))
            elif src in errors:
                items.append(RenameItem(src, src, ok=False, error=errors[src]))
            else:
                items.append(RenameItem(src, dst))

    return RenameResult(items, dry_run=dry_run)


# ---------------------------------------------------------------------------
# 图片信息
# ---------------------------------------------------------------------------


@dataclass
class ImageInfo:
    """单张图片的基本信息。"""

    path: Path
    ok: bool
    width: int = 0
    height: int = 0
    format: str = ""
    size: int = 0
    error: str = ""


def inspect_images(input_path: Path | str) -> list[ImageInfo]:
    """读取输入文件/目录下所有图片的基本信息，不会修改任何文件。"""
    input_path = Path(input_path)
    if not input_path.exists():
        raise FileNotFoundError(f"输入路径不存在: {input_path}")
    infos: list[ImageInfo] = []
    for path in iter_images(input_path):
        size = path.stat().st_size
        try:
            with Image.open(path) as img:
                fmt = img.format or path.suffix.lstrip(".").upper()
                infos.append(ImageInfo(path, True, img.width, img.height, fmt, size))
        except UnidentifiedImageError:
            infos.append(
                ImageInfo(path, False, size=size, error="无法识别的图片文件（可能已损坏）")
            )
        except Exception as exc:  # noqa: BLE001 - 单个文件失败不影响其他文件
            infos.append(ImageInfo(path, False, size=size, error=str(exc)))
    return infos


# ---------------------------------------------------------------------------
# 拼图 / 九宫格
# ---------------------------------------------------------------------------


@dataclass
class CollageResult:
    """拼图结果。"""

    output: Path
    used: int
    skipped: int


def _center_square(img: Image.Image, size: int) -> Image.Image:
    """居中裁剪成正方形并缩放到指定边长。"""
    w, h = img.size
    side = min(w, h)
    left, top = (w - side) // 2, (h - side) // 2
    square = img.crop((left, top, left + side, top + side))
    return square.resize((size, size), Image.Resampling.LANCZOS)


def make_collage(
    input_path: Path | str,
    output: Path | str,
    columns: int = 3,
    cell_size: int = 400,
    gap: int = 0,
    background: str = "#ffffff",
    quality: int = 90,
) -> CollageResult:
    """把多张图片按网格拼成一张图（默认 3 列，9 张图就是九宫格）。"""
    if columns < 1:
        raise ValueError("columns 必须大于 0")
    if cell_size < 1:
        raise ValueError("cell_size 必须大于 0")
    if gap < 0:
        raise ValueError("gap 不能为负数")
    input_path = Path(input_path)
    if not input_path.exists():
        raise FileNotFoundError(f"输入路径不存在: {input_path}")
    files = iter_images(input_path)
    if not files:
        raise ValueError("没有找到可拼接的图片")

    bg = parse_color(background)
    cells: list[Image.Image] = []
    skipped = 0
    for path in files:
        try:
            img = _open_image(path).convert("RGB")
        except (UnidentifiedImageError, OSError):
            skipped += 1
            continue
        cells.append(_center_square(img, cell_size))
    if not cells:
        raise ValueError("没有可拼接的图片（全部无法识别）")

    rows = (len(cells) + columns - 1) // columns
    used_cols = min(columns, len(cells))
    canvas_w = used_cols * cell_size + (used_cols - 1) * gap
    canvas_h = rows * cell_size + (rows - 1) * gap
    canvas = Image.new("RGB", (canvas_w, canvas_h), bg)
    for i, cell in enumerate(cells):
        row, col = divmod(i, columns)
        canvas.paste(cell, (col * (cell_size + gap), row * (cell_size + gap)))

    output = Path(output)
    _save_image(canvas, output, quality=quality)
    return CollageResult(output, len(cells), skipped)
