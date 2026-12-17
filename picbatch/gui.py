"""PicBatch 图形界面（基于 PySide6 / Qt）。

双击 PicBatch.exe 或运行 `picbatch gui` 打开的桌面窗口：
左侧选择功能，右侧填写参数、点击按钮执行，底部显示处理日志。
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable, Optional

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap, QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from . import __version__
from .cli import (
    format_collage_result,
    format_info,
    format_rename_result,
    format_report,
)
from .core import (
    WATERMARK_POSITIONS,
    batch_compress,
    batch_convert,
    batch_rename,
    batch_resize,
    batch_watermark,
    make_collage,
)

IMAGE_FILTER = (
    "图片文件 (*.jpg *.jpeg *.png *.webp *.bmp *.gif *.tif *.tiff);;所有文件 (*)"
)

STYLE_SHEET = """
* {
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", sans-serif;
    font-size: 13px;
}
QMainWindow, #contentRoot {
    background-color: #f3f4f6;
}
QScrollArea {
    background: transparent;
    border: none;
}
QScrollArea > QWidget > QWidget {
    background: transparent;
}
#sidebar {
    background-color: #111827;
}
#appTitle {
    color: #ffffff;
    font-size: 21px;
    font-weight: 700;
}
#appSubtitle {
    color: #9ca3af;
    font-size: 12px;
}
QPushButton#navButton {
    background-color: transparent;
    color: #d1d5db;
    border: none;
    border-radius: 8px;
    padding: 11px 14px;
    text-align: left;
    font-size: 14px;
}
QPushButton#navButton:hover {
    background-color: #1f2937;
    color: #ffffff;
}
QPushButton#navButton:checked {
    background-color: #2563eb;
    color: #ffffff;
    font-weight: 600;
}
#versionLabel {
    color: #9ca3af;
    background-color: #1f2937;
    border-radius: 9px;
    padding: 4px 0;
    font-size: 12px;
}
#card {
    background-color: #ffffff;
    border: 1px solid #e5e7eb;
    border-radius: 12px;
}
#pageTitle {
    font-size: 22px;
    font-weight: 700;
    color: #111827;
}
#pageDesc {
    color: #6b7280;
}
#fieldLabel {
    color: #374151;
    font-weight: 600;
}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #ffffff;
    border: 1px solid #d1d5db;
    border-radius: 7px;
    padding: 7px 10px;
    min-height: 20px;
    color: #111827;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border: 1px solid #2563eb;
}
QPushButton {
    background-color: #ffffff;
    border: 1px solid #d1d5db;
    border-radius: 7px;
    padding: 7px 14px;
    color: #1f2937;
}
QPushButton:hover {
    background-color: #f3f4f6;
}
QPushButton#primaryButton {
    background-color: #2563eb;
    border: none;
    color: #ffffff;
    font-size: 14px;
    font-weight: 600;
    padding: 11px 28px;
    border-radius: 8px;
}
QPushButton#primaryButton:hover {
    background-color: #1d4ed8;
}
QPushButton#primaryButton:disabled {
    background-color: #93c5fd;
}
#logPanel {
    background-color: #ffffff;
    border: 1px solid #e5e7eb;
    border-radius: 12px;
}
#logTitle {
    color: #374151;
    font-weight: 700;
}
#statusLabel {
    color: #6b7280;
    font-weight: 600;
}
QTextEdit#logBox {
    background-color: #f9fafb;
    border: 1px solid #e5e7eb;
    border-radius: 8px;
    padding: 4px;
    font-family: "Consolas", "Microsoft YaHei UI", monospace;
    font-size: 12px;
    color: #1f2937;
}
QSlider::groove:horizontal {
    height: 6px;
    background: #e5e7eb;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: #2563eb;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    width: 16px;
    height: 16px;
    margin: -5px 0;
    border-radius: 8px;
    background: #2563eb;
}
"""


# ---------------------------------------------------------------------------
# 工具函数与通用控件
# ---------------------------------------------------------------------------


def _asset_path(name: str) -> Path:
    """定位打包资源（开发环境从包目录读，PyInstaller 单文件从解包目录读）。"""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / "picbatch" / "assets" / name
    return Path(__file__).resolve().parent / "assets" / name


def _parse_optional_int(text: str, name: str) -> Optional[int]:
    text = text.strip()
    if not text:
        return None
    try:
        value = int(text)
    except ValueError:
        raise ValueError(f"{name}必须是整数") from None
    if value <= 0:
        raise ValueError(f"{name}必须大于 0")
    return value


def _is_light(hex_color: str) -> bool:
    return QColor(hex_color).lightness() > 150


class PathPicker(QWidget):
    """路径输入行：输入框 + 选择按钮。mode: input / dir / save。"""

    def __init__(
        self,
        mode: str = "input",
        default: str = "",
        placeholder: str = "",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.mode = mode
        self.edit = QLineEdit(default)
        self.edit.setPlaceholderText(placeholder)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        row.addWidget(self.edit, 1)
        if mode == "input":
            btn_file = QPushButton("选择图片")
            btn_file.clicked.connect(self._pick_file)
            row.addWidget(btn_file)
            btn_dir = QPushButton("选择文件夹")
            btn_dir.clicked.connect(self._pick_dir)
            row.addWidget(btn_dir)
        elif mode == "dir":
            btn = QPushButton("选择文件夹")
            btn.clicked.connect(self._pick_dir)
            row.addWidget(btn)
        else:  # save
            btn = QPushButton("另存为...")
            btn.clicked.connect(self._pick_save)
            row.addWidget(btn)

    def _pick_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择图片", "", IMAGE_FILTER)
        if path:
            self.edit.setText(path)

    def _pick_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "选择文件夹")
        if path:
            self.edit.setText(path)

    def _pick_save(self) -> None:
        start = self.edit.text().strip() or "collage.jpg"
        path, _ = QFileDialog.getSaveFileName(self, "保存为", start, IMAGE_FILTER)
        if path:
            self.edit.setText(path)

    def text(self) -> str:
        return self.edit.text().strip()


class SliderField(QWidget):
    """滑块 + 数值标签。"""

    def __init__(
        self, minimum: int, maximum: int, value: int, parent: Optional[QWidget] = None
    ) -> None:
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(minimum, maximum)
        self.slider.setValue(value)
        self.slider.setMinimumWidth(220)
        self.value_label = QLabel(str(value))
        self.value_label.setFixedWidth(40)
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.slider, 1)
        row.addWidget(self.value_label)
        self.slider.valueChanged.connect(lambda v: self.value_label.setText(str(v)))

    def value(self) -> int:
        return int(self.slider.value())


class ColorButton(QPushButton):
    """点击弹出颜色选择器，按钮本身显示当前颜色。"""

    def __init__(self, color: str = "#ffffff", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._color = color
        self.setFixedWidth(120)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked.connect(self._choose)
        self._refresh()

    def _refresh(self) -> None:
        self.setText(self._color)
        text_color = "#111827" if _is_light(self._color) else "#ffffff"
        self.setStyleSheet(
            f"QPushButton {{ background-color: {self._color}; color: {text_color}; "
            f"border: 1px solid #d1d5db; border-radius: 6px; padding: 6px 10px; }}"
        )

    def _choose(self) -> None:
        color = QColorDialog.getColor(QColor(self._color), self, "选择颜色")
        if color.isValid():
            self._color = color.name()
            self._refresh()

    def color(self) -> str:
        return self._color


def _primary_button(text: str, handler: Callable[[], None]) -> QPushButton:
    btn = QPushButton(text)
    btn.setObjectName("primaryButton")
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.clicked.connect(handler)
    return btn


def _secondary_button(text: str, handler: Callable[[], None]) -> QPushButton:
    btn = QPushButton(text)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.clicked.connect(handler)
    return btn


def _add_shadow(widget: QWidget, blur: float = 26, dy: float = 5, alpha: int = 26) -> None:
    """给卡片加一层柔和的投影，增强立体感。"""
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, dy)
    effect.setColor(QColor(15, 23, 42, alpha))
    widget.setGraphicsEffect(effect)


class BasePage(QWidget):
    """工具页基类：白色卡片（高度随内容自适应）+ 标题 + 说明 + 表单行 + 按钮。"""

    def __init__(self, app: "MainWindow", title: str, description: str) -> None:
        super().__init__()
        self.app = app
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.card = QFrame()
        self.card.setObjectName("card")
        _add_shadow(self.card)
        outer.addWidget(self.card)
        outer.addStretch(1)

        body = QVBoxLayout(self.card)
        body.setContentsMargins(28, 24, 28, 24)
        body.setSpacing(10)

        title_label = QLabel(title)
        title_label.setObjectName("pageTitle")
        body.addWidget(title_label)

        desc_label = QLabel(description)
        desc_label.setObjectName("pageDesc")
        desc_label.setWordWrap(True)
        body.addWidget(desc_label)

        self.form = QGridLayout()
        self.form.setContentsMargins(0, 14, 0, 0)
        self.form.setHorizontalSpacing(14)
        self.form.setVerticalSpacing(12)
        self.form.setColumnMinimumWidth(0, 84)
        self.form.setColumnStretch(1, 1)
        body.addLayout(self.form)

        self._row = 0
        self._body = body

    def add_row(self, label: str, widget: QWidget, hint: str = "") -> None:
        label_widget = QLabel(label)
        label_widget.setObjectName("fieldLabel")
        label_widget.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.form.addWidget(label_widget, self._row, 0)
        if hint:
            holder = QWidget()
            v = QVBoxLayout(holder)
            v.setContentsMargins(0, 0, 0, 0)
            v.setSpacing(4)
            v.addWidget(widget)
            hint_label = QLabel(hint)
            hint_label.setObjectName("pageDesc")
            hint_label.setWordWrap(True)
            v.addWidget(hint_label)
            self.form.addWidget(holder, self._row, 1)
        else:
            self.form.addWidget(widget, self._row, 1)
        self._row += 1

    def add_buttons(self, *buttons: QPushButton) -> None:
        box = QHBoxLayout()
        box.setSpacing(10)
        box.setContentsMargins(0, 14, 0, 0)
        for btn in buttons:
            box.addWidget(btn)
        box.addStretch(1)
        self._body.addLayout(box)


# ---------------------------------------------------------------------------
# 各功能页面
# ---------------------------------------------------------------------------


class CompressPage(BasePage):
    def __init__(self, app: "MainWindow") -> None:
        super().__init__(
            app,
            "压缩图片",
            "批量压缩图片体积；可限制最大宽高（等比缩小），默认保持原格式。",
        )
        self.input = PathPicker("input", placeholder="选择图片或文件夹")
        self.output = PathPicker("dir", default="output", placeholder="输出目录")
        self.quality = SliderField(1, 100, 85)
        self.max_w = QLineEdit()
        self.max_w.setPlaceholderText("不限制")
        self.max_w.setFixedWidth(110)
        self.max_h = QLineEdit()
        self.max_h.setPlaceholderText("不限制")
        self.max_h.setFixedWidth(110)
        self.format = QComboBox()
        self.format.addItems(["保持原格式", "jpg", "png", "webp"])
        self.format.setFixedWidth(140)

        self.add_row("输入", self.input)
        self.add_row("输出目录", self.output)
        self.add_row("压缩质量", self.quality)

        size_row = QWidget()
        h = QHBoxLayout(size_row)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        h.addWidget(QLabel("宽"))
        h.addWidget(self.max_w)
        h.addWidget(QLabel("高"))
        h.addWidget(self.max_h)
        h.addStretch(1)
        self.add_row("最大宽高", size_row, hint="留空表示不限制；超过时等比缩小")
        self.add_row("输出格式", self.format)
        self.add_buttons(_primary_button("开始压缩", self.run))

    def run(self) -> None:
        src = self.input.text()
        if not src:
            QMessageBox.warning(self, "提示", "请先选择输入图片或文件夹。")
            return
        out = self.output.text() or "output"
        try:
            max_w = _parse_optional_int(self.max_w.text(), "最大宽度")
            max_h = _parse_optional_int(self.max_h.text(), "最大高度")
        except ValueError as exc:
            QMessageBox.warning(self, "参数错误", str(exc))
            return
        quality = self.quality.value()
        fmt = self.format.currentText()
        target_format = None if fmt == "保持原格式" else fmt

        def task() -> str:
            result = batch_compress(
                src,
                out,
                quality=quality,
                max_width=max_w,
                max_height=max_h,
                target_format=target_format,
            )
            text, _ = format_report(result)
            return text

        self.app.run_task("压缩图片", task)


class ConvertPage(BasePage):
    def __init__(self, app: "MainWindow") -> None:
        super().__init__(
            app,
            "格式转换",
            "批量转换图片格式：JPG / PNG / WebP / BMP 互转，透明图转 JPG 时自动垫白底。",
        )
        self.input = PathPicker("input", placeholder="选择图片或文件夹")
        self.output = PathPicker("dir", default="output", placeholder="输出目录")
        self.format = QComboBox()
        self.format.addItems(["webp", "jpg", "png", "bmp"])
        self.format.setFixedWidth(140)
        self.quality = SliderField(1, 100, 90)

        self.add_row("输入", self.input)
        self.add_row("输出目录", self.output)
        self.add_row("目标格式", self.format)
        self.add_row("输出质量", self.quality, hint="仅对 JPG / WebP 生效")
        self.add_buttons(_primary_button("开始转换", self.run))

    def run(self) -> None:
        src = self.input.text()
        if not src:
            QMessageBox.warning(self, "提示", "请先选择输入图片或文件夹。")
            return
        out = self.output.text() or "output"
        fmt = self.format.currentText()
        quality = self.quality.value()

        def task() -> str:
            result = batch_convert(src, out, target_format=fmt, quality=quality)
            text, _ = format_report(result)
            return text

        self.app.run_task("转换格式", task)


class WatermarkPage(BasePage):
    def __init__(self, app: "MainWindow") -> None:
        super().__init__(
            app,
            "添加水印",
            "批量给图片添加文字水印，支持 7 种位置，字号、颜色、不透明度可调。",
        )
        self.input = PathPicker("input", placeholder="选择图片或文件夹")
        self.output = PathPicker("dir", default="output", placeholder="输出目录")
        self.text = QLineEdit()
        self.text.setPlaceholderText("例如：© 2026 我的摄影")
        self.position = QComboBox()
        self.position.addItems(list(WATERMARK_POSITIONS))
        self.position.setCurrentText("bottom-right")
        self.position.setFixedWidth(160)
        self.opacity = QDoubleSpinBox()
        self.opacity.setRange(0.0, 1.0)
        self.opacity.setSingleStep(0.05)
        self.opacity.setDecimals(2)
        self.opacity.setValue(0.35)
        self.opacity.setFixedWidth(100)
        self.font_size = QLineEdit()
        self.font_size.setPlaceholderText("自动")
        self.font_size.setFixedWidth(110)
        self.color = ColorButton("#ffffff")

        self.add_row("输入", self.input)
        self.add_row("输出目录", self.output)
        self.add_row("水印文字", self.text)
        self.add_row("水印位置", self.position)
        self.add_row("不透明度", self.opacity)
        self.add_row("字号", self.font_size, hint="留空按图片尺寸自动计算")
        self.add_row("文字颜色", self.color)
        self.add_buttons(_primary_button("开始加水印", self.run))

    def run(self) -> None:
        src = self.input.text()
        if not src:
            QMessageBox.warning(self, "提示", "请先选择输入图片或文件夹。")
            return
        out = self.output.text() or "output"
        text = self.text.text().strip()
        if not text:
            QMessageBox.warning(self, "提示", "请输入水印文字。")
            return
        try:
            font_size = _parse_optional_int(self.font_size.text(), "字号")
        except ValueError as exc:
            QMessageBox.warning(self, "参数错误", str(exc))
            return
        position = self.position.currentText()
        opacity = float(self.opacity.value())
        color = self.color.color()

        def task() -> str:
            result = batch_watermark(
                src,
                out,
                text=text,
                position=position,
                opacity=opacity,
                font_size=font_size,
                color=color,
            )
            text_, _ = format_report(result)
            return text_

        self.app.run_task("添加水印", task)


class ResizePage(BasePage):
    def __init__(self, app: "MainWindow") -> None:
        super().__init__(
            app,
            "缩放裁剪",
            "只填宽度或高度时等比缩放；同时填写时按适配方式处理。",
        )
        self.input = PathPicker("input", placeholder="选择图片或文件夹")
        self.output = PathPicker("dir", default="output", placeholder="输出目录")
        self.width = QLineEdit()
        self.width.setPlaceholderText("不指定")
        self.width.setFixedWidth(110)
        self.height = QLineEdit()
        self.height.setPlaceholderText("不指定")
        self.height.setFixedWidth(110)
        self.fit = QComboBox()
        self.fit.addItems(["cover", "contain", "stretch"])
        self.fit.setFixedWidth(140)

        self.add_row("输入", self.input)
        self.add_row("输出目录", self.output)

        size_row = QWidget()
        h = QHBoxLayout(size_row)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        h.addWidget(QLabel("宽"))
        h.addWidget(self.width)
        h.addWidget(QLabel("高"))
        h.addWidget(self.height)
        h.addStretch(1)
        self.add_row("目标尺寸", size_row, hint="宽高至少填一个（像素）；只填一个时等比缩放")
        self.add_row(
            "适配方式",
            self.fit,
            hint="同时填宽高时生效：cover 填满并居中裁剪 / contain 完整放进目标框 / stretch 直接拉伸",
        )
        self.add_buttons(_primary_button("开始缩放", self.run))

    def run(self) -> None:
        src = self.input.text()
        if not src:
            QMessageBox.warning(self, "提示", "请先选择输入图片或文件夹。")
            return
        out = self.output.text() or "output"
        try:
            width = _parse_optional_int(self.width.text(), "宽度")
            height = _parse_optional_int(self.height.text(), "高度")
        except ValueError as exc:
            QMessageBox.warning(self, "参数错误", str(exc))
            return
        if width is None and height is None:
            QMessageBox.warning(self, "参数错误", "宽度和高度至少填一个。")
            return
        fit = self.fit.currentText()

        def task() -> str:
            result = batch_resize(src, out, width=width, height=height, fit=fit)
            text, _ = format_report(result)
            return text

        self.app.run_task("缩放裁剪", task)


class RenamePage(BasePage):
    def __init__(self, app: "MainWindow") -> None:
        super().__init__(
            app,
            "批量重命名",
            "原地重命名图片（每个目录分别编号）。建议先点“预览”确认结果，再执行重命名。",
        )
        self.input = PathPicker("dir", placeholder="选择图片文件夹")
        self.pattern = QLineEdit("image_{index:03d}")
        self.pattern.setMaximumWidth(320)
        self.sort = QComboBox()
        self.sort.addItems(["name", "date", "size"])
        self.sort.setFixedWidth(140)

        self.add_row("输入", self.input)
        self.add_row(
            "命名模板",
            self.pattern,
            hint="占位符：{index} 序号、{name} 原名、{date} 日期（YYYYMMDD）",
        )
        self.add_row(
            "排序方式",
            self.sort,
            hint="name 按文件名 / date 按日期 / size 按大小",
        )
        self.add_buttons(
            _secondary_button("预览", self.preview),
            _primary_button("执行重命名", self.execute),
        )

    def _params(self) -> Optional[tuple[str, str, str]]:
        src = self.input.text()
        if not src:
            QMessageBox.warning(self, "提示", "请先选择输入文件夹。")
            return None
        pattern = self.pattern.text().strip() or "image_{index:03d}"
        return src, pattern, self.sort.currentText()

    def preview(self) -> None:
        params = self._params()
        if not params:
            return
        src, pattern, sort = params

        def task() -> str:
            result = batch_rename(src, pattern=pattern, sort=sort, dry_run=True)
            if not result.items:
                return "没有找到可处理的图片文件。"
            return "预览模式（未实际重命名）：\n" + format_rename_result(result)

        self.app.run_task("预览重命名", task)

    def execute(self) -> None:
        params = self._params()
        if not params:
            return
        src, pattern, sort = params
        answer = QMessageBox.question(
            self,
            "确认重命名",
            f"将原地重命名 {src} 中的图片，确定继续吗？",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        def task() -> str:
            result = batch_rename(src, pattern=pattern, sort=sort)
            if not result.items:
                return "没有找到可处理的图片文件。"
            return format_rename_result(result)

        self.app.run_task("重命名", task)


class InfoPage(BasePage):
    def __init__(self, app: "MainWindow") -> None:
        super().__init__(
            app,
            "图片信息",
            "批量查看图片的格式、尺寸和文件大小，不会修改任何文件。",
        )
        self.input = PathPicker("input", placeholder="选择图片或文件夹")
        self.add_row("输入", self.input)
        self.add_buttons(_primary_button("查看信息", self.run))

    def run(self) -> None:
        src = self.input.text()
        if not src:
            QMessageBox.warning(self, "提示", "请先选择输入图片或文件夹。")
            return

        def task() -> str:
            text, _ = format_info(src)
            return text

        self.app.run_task("查看信息", task)


class CollagePage(BasePage):
    def __init__(self, app: "MainWindow") -> None:
        super().__init__(
            app,
            "拼图（九宫格）",
            "把多张图片按网格拼成一张图；每格会居中裁剪为正方形。",
        )
        self.input = PathPicker("input", placeholder="选择图片或文件夹")
        self.output = PathPicker("save", default="collage.jpg", placeholder="输出文件路径")
        self.columns = QSpinBox()
        self.columns.setRange(1, 10)
        self.columns.setValue(3)
        self.columns.setFixedWidth(90)
        self.cell = QSpinBox()
        self.cell.setRange(50, 4000)
        self.cell.setSingleStep(50)
        self.cell.setValue(400)
        self.cell.setFixedWidth(110)
        self.gap = QSpinBox()
        self.gap.setRange(0, 200)
        self.gap.setValue(0)
        self.gap.setFixedWidth(90)
        self.background = ColorButton("#ffffff")

        self.add_row("输入", self.input)
        self.add_row("输出文件", self.output)
        self.add_row("每行数量", self.columns, hint="默认 3，9 张图就是九宫格")
        self.add_row("格子边长", self.cell, hint="每格边长（像素）")
        self.add_row("格子间距", self.gap, hint="格子之间的间隔（像素）")
        self.add_row("背景颜色", self.background)
        self.add_buttons(_primary_button("生成拼图", self.run))

    def run(self) -> None:
        src = self.input.text()
        if not src:
            QMessageBox.warning(self, "提示", "请先选择输入图片或文件夹。")
            return
        out = self.output.text() or "collage.jpg"
        columns = int(self.columns.value())
        cell = int(self.cell.value())
        gap = int(self.gap.value())
        background = self.background.color()

        def task() -> str:
            result = make_collage(
                src,
                out,
                columns=columns,
                cell_size=cell,
                gap=gap,
                background=background,
            )
            return format_collage_result(result, columns)

        self.app.run_task("拼图", task)


# ---------------------------------------------------------------------------
# 主窗口
# ---------------------------------------------------------------------------


class TaskWorker(QThread):
    """在后台线程执行任务，避免界面卡顿。"""

    done = Signal(str)

    def __init__(self, func: Callable[[], str], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._func = func

    def run(self) -> None:
        try:
            text = self._func()
        except Exception as exc:  # noqa: BLE001
            text = f"错误：{exc}"
        self.done.emit(text)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"PicBatch 图片批处理工具 v{__version__}")
        self.resize(1080, 820)
        self.setMinimumSize(960, 700)
        icon_path = _asset_path("icon.ico")
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self._worker: Optional[TaskWorker] = None
        self._nav_buttons: dict[str, QPushButton] = {}
        self._page_widgets: dict[str, BasePage] = {}
        self._scroll_widgets: dict[str, QScrollArea] = {}

        root = QWidget()
        root.setObjectName("contentRoot")
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_sidebar())

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(22, 20, 22, 18)
        content_layout.setSpacing(12)
        layout.addWidget(content, 1)

        self.pages = QStackedWidget()
        for key, cls in (
            ("compress", CompressPage),
            ("convert", ConvertPage),
            ("watermark", WatermarkPage),
            ("resize", ResizePage),
            ("rename", RenamePage),
            ("info", InfoPage),
            ("collage", CollagePage),
        ):
            page = cls(self)
            self._page_widgets[key] = page
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            scroll.setWidget(page)
            self._scroll_widgets[key] = scroll
            self.pages.addWidget(scroll)
        content_layout.addWidget(self.pages, 1)
        content_layout.addWidget(self._build_log_panel())

        self.show_page("compress")

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(210)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(14, 20, 14, 16)
        layout.setSpacing(4)

        header = QHBoxLayout()
        header.setSpacing(10)
        logo_path = _asset_path("icon.png")
        if logo_path.exists():
            logo = QLabel()
            logo.setPixmap(
                QPixmap(str(logo_path)).scaled(
                    38,
                    38,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            header.addWidget(logo)
        title_box = QVBoxLayout()
        title_box.setSpacing(0)
        title = QLabel("PicBatch")
        title.setObjectName("appTitle")
        subtitle = QLabel("图片批处理工具")
        subtitle.setObjectName("appSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch(1)
        layout.addLayout(header)
        layout.addSpacing(14)

        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet("background-color: #1f2937; border: none;")
        layout.addWidget(divider)
        layout.addSpacing(10)

        group = QButtonGroup(self)
        group.setExclusive(True)
        entries = [
            ("compress", "📦", "压缩图片"),
            ("convert", "🔄", "格式转换"),
            ("watermark", "💧", "添加水印"),
            ("resize", "📐", "缩放裁剪"),
            ("rename", "✏️", "批量重命名"),
            ("info", "ℹ️", "图片信息"),
            ("collage", "🧩", "拼图"),
        ]
        for key, icon, label in entries:
            btn = QPushButton(f"{icon}  {label}")
            btn.setObjectName("navButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, k=key: self.show_page(k))
            layout.addWidget(btn)
            group.addButton(btn)
            self._nav_buttons[key] = btn

        layout.addStretch(1)
        version = QLabel(f"v{__version__}")
        version.setObjectName("versionLabel")
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(version)
        return sidebar

    def _build_log_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("logPanel")
        panel.setFixedHeight(200)
        _add_shadow(panel, blur=24, dy=4, alpha=22)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(14, 10, 14, 12)
        layout.setSpacing(8)

        header = QHBoxLayout()
        title = QLabel("输出日志")
        title.setObjectName("logTitle")
        header.addWidget(title)
        header.addStretch(1)
        self.status_label = QLabel("就绪")
        self.status_label.setObjectName("statusLabel")
        header.addWidget(self.status_label)
        clear_btn = QPushButton("清空")
        clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        clear_btn.clicked.connect(self.clear_log)
        header.addWidget(clear_btn)
        layout.addLayout(header)

        self.log_box = QTextEdit()
        self.log_box.setObjectName("logBox")
        self.log_box.setReadOnly(True)
        layout.addWidget(self.log_box, 1)
        return panel

    def show_page(self, key: str) -> None:
        self.pages.setCurrentWidget(self._scroll_widgets[key])
        for k, btn in self._nav_buttons.items():
            btn.setChecked(k == key)

    def run_task(self, label: str, func: Callable[[], str]) -> None:
        if self._worker is not None and self._worker.isRunning():
            QMessageBox.information(self, "请稍候", "当前有任务正在处理中，请等待完成。")
            return
        self._set_status(f"正在{label}...", "#2563eb")
        self.append_log(f"\n>>> {label}\n")
        worker = TaskWorker(func, self)
        worker.done.connect(self._on_task_done)
        self._worker = worker
        worker.start()

    def _on_task_done(self, text: str) -> None:
        self.append_log(text + "\n")
        if text.startswith("错误："):
            self._set_status("出错", "#dc2626")
        else:
            self._set_status("完成", "#16a34a")

    def _set_status(self, text: str, color: str = "#6b7280") -> None:
        self.status_label.setText(text)
        self.status_label.setStyleSheet(f"color: {color}; font-weight: 600;")

    def append_log(self, text: str) -> None:
        self.log_box.moveCursor(QTextCursor.MoveOperation.End)
        self.log_box.insertPlainText(text)
        self.log_box.moveCursor(QTextCursor.MoveOperation.End)

    def clear_log(self) -> None:
        self.log_box.clear()
        self._set_status("就绪")


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyleSheet(STYLE_SHEET)
    icon_path = _asset_path("icon.ico")
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    window = MainWindow()
    window.show()
    return app.exec()
