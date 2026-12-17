"""PicBatch 核心功能与命令行测试。"""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from picbatch.cli import format_size, main
from picbatch.core import (
    WATERMARK_POSITIONS,
    add_watermark,
    batch_compress,
    batch_convert,
    batch_process,
    batch_watermark,
    compress_image,
    convert_image,
    iter_images,
    parse_color,
)


def make_image(
    path: Path,
    size: tuple[int, int] = (400, 300),
    color: tuple[int, ...] = (220, 60, 60),
    mode: str = "RGB",
) -> Path:
    """生成一张测试图片。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new(mode, size, color).save(path)
    return path


# ---------------------------------------------------------------------------
# 压缩
# ---------------------------------------------------------------------------


def test_compress_keeps_dimensions(tmp_path: Path) -> None:
    src = make_image(tmp_path / "src.jpg", size=(800, 600))
    dst = tmp_path / "out.jpg"
    compress_image(src, dst, quality=40)
    assert dst.exists()
    with Image.open(dst) as img:
        assert img.size == (800, 600)


def test_compress_respects_max_width(tmp_path: Path) -> None:
    src = make_image(tmp_path / "src.png", size=(1000, 500))
    dst = tmp_path / "out.png"
    compress_image(src, dst, max_width=400)
    with Image.open(dst) as img:
        assert img.size == (400, 200)


def test_compress_respects_max_height(tmp_path: Path) -> None:
    src = make_image(tmp_path / "src.png", size=(500, 1000))
    dst = tmp_path / "out.png"
    compress_image(src, dst, max_height=250)
    with Image.open(dst) as img:
        assert img.size == (125, 250)


def test_compress_does_not_enlarge_small_image(tmp_path: Path) -> None:
    src = make_image(tmp_path / "small.png", size=(100, 50))
    dst = tmp_path / "out.png"
    compress_image(src, dst, max_width=500)
    with Image.open(dst) as img:
        assert img.size == (100, 50)


def test_compress_jpeg_quality_affects_size(tmp_path: Path) -> None:
    # 用渐变图，避免纯色图压缩差异不明显
    src = tmp_path / "gradient.png"
    img = Image.new("RGB", (400, 400))
    px = img.load()
    for x in range(400):
        for y in range(400):
            px[x, y] = ((x * 7) % 256, (y * 5) % 256, ((x + y) * 3) % 256)
    img.save(src)

    high = tmp_path / "high.jpg"
    low = tmp_path / "low.jpg"
    compress_image(src, high, quality=95)
    compress_image(src, low, quality=30)
    assert low.stat().st_size < high.stat().st_size


# ---------------------------------------------------------------------------
# 格式转换
# ---------------------------------------------------------------------------


def test_convert_png_to_webp(tmp_path: Path) -> None:
    src = make_image(tmp_path / "src.png")
    dst = tmp_path / "out.webp"
    convert_image(src, dst)
    with Image.open(dst) as img:
        assert img.format == "WEBP"


def test_convert_rgba_to_jpg_uses_white_background(tmp_path: Path) -> None:
    src = tmp_path / "alpha.png"
    Image.new("RGBA", (60, 40), (0, 0, 0, 0)).save(src)  # 全透明
    dst = tmp_path / "out.jpg"
    convert_image(src, dst)
    with Image.open(dst) as img:
        assert img.format == "JPEG"
        assert img.mode == "RGB"
        r, g, b = img.getpixel((10, 10))
        assert r > 250 and g > 250 and b > 250


# ---------------------------------------------------------------------------
# 水印
# ---------------------------------------------------------------------------


def test_watermark_keeps_size_and_changes_pixels(tmp_path: Path) -> None:
    src = make_image(tmp_path / "src.png", size=(600, 400), color=(30, 120, 200))
    dst = tmp_path / "out.png"
    add_watermark(src, dst, "测试水印", position="bottom-right", opacity=0.6)
    assert dst.exists()
    with Image.open(dst) as marked:
        assert marked.size == (600, 400)
    with Image.open(src) as orig:
        orig_rgb = orig.convert("RGB")
        marked_rgb = Image.open(dst).convert("RGB")
        diffs = sum(
            1
            for x in range(0, 600, 4)
            for y in range(0, 400, 4)
            if orig_rgb.getpixel((x, y)) != marked_rgb.getpixel((x, y))
        )
    assert diffs > 0


@pytest.mark.parametrize("position", WATERMARK_POSITIONS)
def test_watermark_all_positions(tmp_path: Path, position: str) -> None:
    src = make_image(tmp_path / "src.png", size=(300, 200))
    dst = tmp_path / f"{position}.png"
    add_watermark(src, dst, "WM", position=position)
    assert dst.exists()


def test_watermark_rejects_invalid_position(tmp_path: Path) -> None:
    src = make_image(tmp_path / "src.png")
    with pytest.raises(ValueError):
        add_watermark(src, tmp_path / "out.png", "x", position="nowhere")


def test_watermark_rejects_empty_text(tmp_path: Path) -> None:
    src = make_image(tmp_path / "src.png")
    with pytest.raises(ValueError):
        add_watermark(src, tmp_path / "out.png", "")


def test_watermark_long_text_auto_shrinks_to_fit(tmp_path: Path) -> None:
    src = make_image(tmp_path / "small.png", size=(200, 120), color=(20, 20, 20))
    dst = tmp_path / "out.png"
    add_watermark(
        src,
        dst,
        "这是一段非常非常长的水印文字内容用来测试自动缩小",
        position="bottom-center",
        opacity=0.8,
    )
    assert dst.exists()
    # 文字自动缩小后不应碰到图片左右边缘
    with Image.open(dst) as img:
        rgb = img.convert("RGB")
        edges = [rgb.getpixel((0, y)) for y in range(120)]
        edges += [rgb.getpixel((199, y)) for y in range(120)]
    assert all(px == (20, 20, 20) for px in edges)


# ---------------------------------------------------------------------------
# EXIF 方向
# ---------------------------------------------------------------------------


def test_compress_applies_exif_orientation(tmp_path: Path) -> None:
    src = tmp_path / "rotated.jpg"
    exif = Image.Exif()
    exif[0x0112] = 6  # 手机竖拍常见的顺时针旋转 90°
    Image.new("RGB", (100, 50), (200, 100, 50)).save(src, exif=exif)

    dst = tmp_path / "out.jpg"
    compress_image(src, dst, quality=90)
    with Image.open(dst) as out:
        assert out.size == (50, 100)


# ---------------------------------------------------------------------------
# 批量处理
# ---------------------------------------------------------------------------


def test_batch_compress_keeps_relative_structure(tmp_path: Path) -> None:
    src_dir = tmp_path / "photos"
    make_image(src_dir / "a.jpg")
    make_image(src_dir / "sub" / "b.png")
    (src_dir / "notes.txt").write_text("not an image", encoding="utf-8")
    out_dir = tmp_path / "out"

    result = batch_compress(src_dir, out_dir, quality=60)
    assert result.ok_count == 2
    assert result.failed_count == 0
    assert (out_dir / "a.jpg").exists()
    assert (out_dir / "sub" / "b.png").exists()
    assert not (out_dir / "notes.txt").exists()


def test_batch_convert_changes_extension(tmp_path: Path) -> None:
    src = make_image(tmp_path / "photo.png")
    out_dir = tmp_path / "out"
    result = batch_convert(src, out_dir, "webp")
    assert result.ok_count == 1
    assert (out_dir / "photo.webp").exists()


def test_batch_skips_files_in_output_dir(tmp_path: Path) -> None:
    src_dir = tmp_path / "photos"
    make_image(src_dir / "a.jpg")
    out_dir = src_dir / "out"
    first = batch_compress(src_dir, out_dir, quality=70)
    assert first.ok_count == 1
    # 第二次运行不应把输出目录里的图片再处理一遍
    second = batch_compress(src_dir, out_dir, quality=70)
    assert second.ok_count == 1


def test_batch_continues_after_corrupted_file(tmp_path: Path) -> None:
    src_dir = tmp_path / "photos"
    make_image(src_dir / "good.png")
    (src_dir / "bad.png").write_bytes(b"not a real image")
    result = batch_compress(src_dir, tmp_path / "out", quality=70)
    assert result.ok_count == 1
    assert result.failed_count == 1
    failed = [r for r in result.results if not r.ok]
    assert failed[0].src.name == "bad.png"
    assert failed[0].error


def test_batch_watermark(tmp_path: Path) -> None:
    src_dir = tmp_path / "pics"
    make_image(src_dir / "a.png", size=(300, 200))
    make_image(src_dir / "b.jpg", size=(320, 240))
    out = tmp_path / "out"
    result = batch_watermark(
        src_dir, out, text="© 2026", position="center", opacity=0.4
    )
    assert result.ok_count == 2
    assert (out / "a.png").exists()
    assert (out / "b.jpg").exists()


def test_batch_missing_input_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        batch_process(tmp_path / "nope", tmp_path / "out", lambda s, d: None)


def test_iter_images_single_file(tmp_path: Path) -> None:
    src = make_image(tmp_path / "a.png")
    assert iter_images(src) == [src]
    txt = tmp_path / "b.txt"
    txt.write_text("x", encoding="utf-8")
    assert iter_images(txt) == []


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------


def test_parse_color() -> None:
    assert parse_color("#ffffff") == (255, 255, 255)
    assert parse_color("fff") == (255, 255, 255)
    assert parse_color("#1a2B3c") == (26, 43, 60)
    with pytest.raises(ValueError):
        parse_color("#12")


def test_format_size() -> None:
    assert format_size(0) == "0 B"
    assert format_size(1024) == "1.0 KB"
    assert format_size(5 * 1024 * 1024) == "5.0 MB"


# ---------------------------------------------------------------------------
# 命令行
# ---------------------------------------------------------------------------


def test_cli_compress(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    src = make_image(tmp_path / "in" / "a.png", size=(200, 100))
    out = tmp_path / "out"
    code = main(["compress", str(src), "-o", str(out), "-q", "70"])
    assert code == 0
    assert (out / "a.png").exists()
    assert "完成：成功 1 个" in capsys.readouterr().out


def test_cli_missing_input(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["compress", str(tmp_path / "nope"), "-o", str(tmp_path / "out")])
    assert code == 2
    assert "错误" in capsys.readouterr().err


def test_cli_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["--version"])
    assert excinfo.value.code == 0
    assert "picbatch" in capsys.readouterr().out
