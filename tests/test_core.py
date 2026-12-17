"""PicBatch 核心功能与命令行测试。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from PIL import Image

from picbatch.cli import format_size, main, run_interactive
from picbatch.core import (
    WATERMARK_POSITIONS,
    add_watermark,
    batch_compress,
    batch_convert,
    batch_process,
    batch_rename,
    batch_resize,
    batch_watermark,
    compress_image,
    convert_image,
    inspect_images,
    iter_images,
    make_collage,
    parse_color,
    resize_image,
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


# ---------------------------------------------------------------------------
# 缩放 / 裁剪
# ---------------------------------------------------------------------------


def test_resize_cover_crops_center(tmp_path: Path) -> None:
    src = make_image(tmp_path / "src.png", size=(400, 200), color=(10, 10, 10))
    dst = tmp_path / "out.png"
    resize_image(src, dst, width=200, height=200, fit="cover")
    with Image.open(dst) as img:
        assert img.size == (200, 200)


def test_resize_contain_keeps_aspect(tmp_path: Path) -> None:
    src = make_image(tmp_path / "src.png", size=(400, 200))
    dst = tmp_path / "out.png"
    resize_image(src, dst, width=300, height=300, fit="contain")
    with Image.open(dst) as img:
        assert img.size == (300, 150)


def test_resize_stretch(tmp_path: Path) -> None:
    src = make_image(tmp_path / "src.png", size=(400, 200))
    dst = tmp_path / "out.png"
    resize_image(src, dst, width=300, height=300, fit="stretch")
    with Image.open(dst) as img:
        assert img.size == (300, 300)


def test_resize_single_dimension_keeps_ratio(tmp_path: Path) -> None:
    src = make_image(tmp_path / "src.png", size=(400, 200))
    dst_w = tmp_path / "w.png"
    resize_image(src, dst_w, width=100)
    with Image.open(dst_w) as img:
        assert img.size == (100, 50)
    dst_h = tmp_path / "h.png"
    resize_image(src, dst_h, height=100)
    with Image.open(dst_h) as img:
        assert img.size == (200, 100)


def test_resize_requires_dimension(tmp_path: Path) -> None:
    src = make_image(tmp_path / "src.png")
    with pytest.raises(ValueError):
        resize_image(src, tmp_path / "out.png")


def test_batch_resize_keeps_structure(tmp_path: Path) -> None:
    src_dir = tmp_path / "photos"
    make_image(src_dir / "a.png", size=(400, 200))
    make_image(src_dir / "sub" / "b.png", size=(300, 300))
    result = batch_resize(
        src_dir, tmp_path / "out", width=100, height=100, fit="cover"
    )
    assert result.ok_count == 2
    with Image.open(tmp_path / "out" / "a.png") as img:
        assert img.size == (100, 100)
    with Image.open(tmp_path / "out" / "sub" / "b.png") as img:
        assert img.size == (100, 100)


# ---------------------------------------------------------------------------
# 批量重命名
# ---------------------------------------------------------------------------


def test_batch_rename_sequence(tmp_path: Path) -> None:
    make_image(tmp_path / "b.png")
    make_image(tmp_path / "a.png")
    make_image(tmp_path / "c.png")
    result = batch_rename(tmp_path)
    assert result.renamed_count == 3
    assert result.failed_count == 0
    names = sorted(p.name for p in tmp_path.glob("*.png"))
    assert names == ["image_001.png", "image_002.png", "image_003.png"]


def test_batch_rename_template(tmp_path: Path) -> None:
    make_image(tmp_path / "a.png")
    make_image(tmp_path / "b.png")
    result = batch_rename(tmp_path, pattern="{name}_{index:02d}", start=0)
    assert result.renamed_count == 2
    assert (tmp_path / "a_00.png").exists()
    assert (tmp_path / "b_01.png").exists()


def test_batch_rename_does_not_clobber_on_shift(tmp_path: Path) -> None:
    # 右移一位：image_001 -> image_002, image_002 -> image_003，不能互相覆盖
    make_image(tmp_path / "image_001.png", color=(255, 0, 0))
    make_image(tmp_path / "image_002.png", color=(0, 0, 255))
    result = batch_rename(tmp_path, pattern="image_{index:03d}", start=2)
    assert result.renamed_count == 2
    assert not (tmp_path / "image_001.png").exists()
    with Image.open(tmp_path / "image_002.png") as img:
        assert img.getpixel((0, 0)) == (255, 0, 0)
    with Image.open(tmp_path / "image_003.png") as img:
        assert img.getpixel((0, 0)) == (0, 0, 255)


def test_batch_rename_dry_run(tmp_path: Path) -> None:
    make_image(tmp_path / "a.png")
    result = batch_rename(tmp_path, dry_run=True)
    assert result.dry_run
    assert result.renamed_count == 1
    assert (tmp_path / "a.png").exists()
    assert not (tmp_path / "image_001.png").exists()


def test_batch_rename_unchanged(tmp_path: Path) -> None:
    make_image(tmp_path / "image_001.png")
    result = batch_rename(tmp_path)
    assert result.unchanged_count == 1
    assert result.renamed_count == 0
    assert (tmp_path / "image_001.png").exists()


def test_batch_rename_duplicate_targets_get_suffix(tmp_path: Path) -> None:
    make_image(tmp_path / "a.png")
    make_image(tmp_path / "b.png")
    result = batch_rename(tmp_path, pattern="photo")
    assert result.renamed_count == 2
    names = sorted(p.name for p in tmp_path.glob("*.png"))
    assert names == ["photo-1.png", "photo.png"]


def test_batch_rename_invalid_pattern_reports_error(tmp_path: Path) -> None:
    make_image(tmp_path / "a.png")
    result = batch_rename(tmp_path, pattern="{unknown}")
    assert result.failed_count == 1
    assert result.items[0].error
    assert (tmp_path / "a.png").exists()


def test_batch_rename_date_placeholder(tmp_path: Path) -> None:
    make_image(tmp_path / "a.png")
    result = batch_rename(tmp_path, pattern="{date}_{index:02d}")
    assert result.renamed_count == 1
    names = list(tmp_path.glob("*.png"))
    assert len(names) == 1
    assert names[0].name[:8].isdigit()


def test_batch_rename_per_directory_numbering(tmp_path: Path) -> None:
    make_image(tmp_path / "d1" / "a.png")
    make_image(tmp_path / "d1" / "b.png")
    make_image(tmp_path / "d2" / "c.png")
    result = batch_rename(tmp_path)
    assert result.renamed_count == 3
    assert (tmp_path / "d1" / "image_001.png").exists()
    assert (tmp_path / "d1" / "image_002.png").exists()
    assert (tmp_path / "d2" / "image_001.png").exists()


# ---------------------------------------------------------------------------
# 图片信息
# ---------------------------------------------------------------------------


def test_inspect_images(tmp_path: Path) -> None:
    make_image(tmp_path / "a.png", size=(120, 80))
    (tmp_path / "broken.jpg").write_bytes(b"not an image")
    infos = inspect_images(tmp_path)
    assert len(infos) == 2
    by_name = {i.path.name: i for i in infos}
    ok = by_name["a.png"]
    assert ok.ok and ok.width == 120 and ok.height == 80 and ok.format == "PNG"
    assert ok.size > 0
    bad = by_name["broken.jpg"]
    assert not bad.ok and bad.error


def test_inspect_images_missing_input(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        inspect_images(tmp_path / "nope")


# ---------------------------------------------------------------------------
# 拼图 / 九宫格
# ---------------------------------------------------------------------------


def test_make_collage_grid(tmp_path: Path) -> None:
    src = tmp_path / "pics"
    for i in range(4):
        make_image(src / f"{i}.png", size=(200, 100), color=(i * 50, 100, 100))
    out = tmp_path / "collage.png"
    result = make_collage(
        src, out, columns=2, cell_size=100, gap=10, background="#000000"
    )
    assert result.used == 4 and result.skipped == 0
    with Image.open(out) as img:
        assert img.size == (2 * 100 + 10, 2 * 100 + 10)  # 210 x 210


def test_make_collage_nine_grid(tmp_path: Path) -> None:
    src = tmp_path / "pics"
    for i in range(9):
        make_image(src / f"{i:02d}.png", size=(120, 80))
    out = tmp_path / "nine.png"
    result = make_collage(src, out, columns=3, cell_size=60)
    assert result.used == 9
    with Image.open(out) as img:
        assert img.size == (180, 180)


def test_make_collage_fewer_than_columns(tmp_path: Path) -> None:
    src = tmp_path / "pics"
    make_image(src / "a.png")
    make_image(src / "b.png")
    out = tmp_path / "two.png"
    result = make_collage(src, out, columns=3, cell_size=50)
    assert result.used == 2
    with Image.open(out) as img:
        assert img.size == (100, 50)


def test_make_collage_skips_broken_and_empty_raises(tmp_path: Path) -> None:
    src = tmp_path / "pics"
    make_image(src / "a.png")
    (src / "bad.png").write_bytes(b"broken")
    out = tmp_path / "c.png"
    result = make_collage(src, out, columns=1, cell_size=50)
    assert result.used == 1 and result.skipped == 1
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(ValueError):
        make_collage(empty, tmp_path / "x.png")


# ---------------------------------------------------------------------------
# 新命令的命令行
# ---------------------------------------------------------------------------


def test_cli_resize(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    src = make_image(tmp_path / "a.png", size=(400, 200))
    out = tmp_path / "out"
    code = main(["resize", str(src), "-o", str(out), "--width", "100", "--height", "100"])
    assert code == 0
    with Image.open(out / "a.png") as img:
        assert img.size == (100, 100)


def test_cli_resize_requires_size(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    src = make_image(tmp_path / "a.png")
    code = main(["resize", str(src), "-o", str(tmp_path / "out")])
    assert code == 2
    assert "至少指定一个" in capsys.readouterr().err


def test_cli_rename(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    make_image(tmp_path / "a.png")
    code = main(["rename", str(tmp_path)])
    assert code == 0
    assert (tmp_path / "image_001.png").exists()
    assert "重命名 1 个" in capsys.readouterr().out


def test_cli_info(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    make_image(tmp_path / "a.png", size=(120, 80))
    code = main(["info", str(tmp_path)])
    assert code == 0
    out = capsys.readouterr().out
    assert "120x80" in out
    assert "共 1 张图片" in out


def test_cli_collage(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    src = tmp_path / "pics"
    for i in range(4):
        make_image(src / f"{i}.png", size=(100, 100))
    out = tmp_path / "c.jpg"
    code = main(["collage", str(src), "-o", str(out), "--columns", "2", "--cell-size", "50"])
    assert code == 0
    assert out.exists()
    assert "2x2" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# 交互式菜单（双击 exe / 无参数启动）
# ---------------------------------------------------------------------------


def _script_inputs(monkeypatch: pytest.MonkeyPatch, answers: list[str]) -> None:
    """用脚本化的输入替换 input()。"""
    it = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(it))


def test_interactive_compress(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    src = make_image(tmp_path / "in" / "a.png", size=(200, 100))
    out = tmp_path / "out"
    _script_inputs(monkeypatch, ["1", str(src), str(out), "70", "", "", "", "0"])
    code = run_interactive()
    assert code == 0
    assert (out / "a.png").exists()
    assert "完成：成功 1 个" in capsys.readouterr().out


def test_interactive_exit(monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    _script_inputs(monkeypatch, ["0"])
    assert run_interactive() == 0
    assert "再见" in capsys.readouterr().out


def test_interactive_invalid_choice_then_exit(
    monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    _script_inputs(monkeypatch, ["9", "0"])
    assert run_interactive() == 0
    assert "无效的编号" in capsys.readouterr().out


def test_interactive_rename_preview_and_confirm(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    make_image(tmp_path / "a.png")
    _script_inputs(monkeypatch, ["5", str(tmp_path), "", "y", "", "0"])
    assert run_interactive() == 0
    assert (tmp_path / "image_001.png").exists()
    out = capsys.readouterr().out
    assert "预览" in out
    assert "重命名 1 个" in out


def test_main_no_args_tty_falls_back_to_console_menu(
    monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    class FakeStdin:
        def isatty(self) -> bool:
            return True

    monkeypatch.setattr(sys, "argv", ["picbatch"])
    monkeypatch.setattr(sys, "stdin", FakeStdin())
    monkeypatch.setitem(sys.modules, "picbatch.gui", None)  # 模拟环境里没有图形界面组件
    _script_inputs(monkeypatch, ["0"])
    assert main() == 0
    assert "PicBatch 图片批处理工具" in capsys.readouterr().out


def test_cli_gui_without_pyside6(
    monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    monkeypatch.setitem(sys.modules, "picbatch.gui", None)
    code = main(["gui"])
    assert code == 2
    assert "图形界面" in capsys.readouterr().err


def test_main_no_args_non_tty_shows_usage(
    monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    class FakeStdin:
        def isatty(self) -> bool:
            return False

    monkeypatch.setattr(sys, "argv", ["picbatch"])
    monkeypatch.setattr(sys, "stdin", FakeStdin())
    with pytest.raises(SystemExit) as excinfo:
        main()
    assert excinfo.value.code == 2
