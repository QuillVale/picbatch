"""PicBatch 核心处理逻辑：压缩、格式转换、文字水印与批量调度。"""

from __future__ import annotations

import os
from dataclasses import dataclass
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
