# PicBatch

> 简单好用的图片批处理工具：压缩、格式转换、水印、缩放裁剪、重命名、拼图，带图形界面、命令行、Android App 和移动端网页版。

[![CI: GitHub Actions](https://github.com/lihanyang527-netizen/picbatch/actions/workflows/ci.yml/badge.svg)](https://github.com/lihanyang527-netizen/picbatch/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

## 特性

- **批量压缩**：自定义质量、限制最大宽高（等比缩放），显著减小图片体积
- **格式转换**：JPG / PNG / WebP / BMP 互转，透明通道自动处理（转 JPG 时自动垫白底，不会发黑）
- **文字水印**：7 种位置、自定义字号 / 颜色 / 不透明度，自带描边保证可读性
- **缩放裁剪**：按宽度或高度等比缩放；同时指定宽高时支持填满后居中裁剪（cover）、完整放进目标框（contain）、直接拉伸（stretch）
- **批量重命名**：按模板统一命名（序号 / 原名 / 日期），支持 `--dry-run` 预览，自动避让冲突、同名互换不互相覆盖
- **图片信息**：批量查看格式、尺寸、文件大小
- **拼图**：多张图一键拼成九宫格 / 网格图，支持自定义列数、格子大小、间距和背景色
- **目录递归**：支持整个文件夹批量处理，保留原有目录结构
- **稳定可靠**：单张图片损坏不影响整批处理，结束时给出汇总统计
- **跨平台**：Windows / macOS / Linux，自动查找系统中文字体
- **零配置**：只有一个依赖（Pillow），命令行即装即用
- **图形界面**：桌面窗口（PySide6 / Qt），左侧选功能、右侧填参数点按钮，双击 `PicBatch.exe` 打开
- **移动端网页版**：手机浏览器打开即用（PWA，可添加到主屏幕、离线可用），7 个功能全部在前端完成，图片不上传
- **开箱即用**：提供 Windows 单文件 exe（PyInstaller 打包），不装 Python 也能直接运行

## 安装

### 方式一：Windows 免安装版

从 [Releases](../../releases) 下载后放到任意目录即可使用，无需安装 Python：

- **图形界面（推荐）**：双击 `PicBatch.exe`，打开桌面窗口，左侧选择功能、右侧填写参数点按钮即可
- **命令行**：`picbatch-cli.exe` 在终端里使用完整命令参数
- **Android App**：`PicBatch-v0.5.0-android.apk` 拷到手机安装即可（最低 Android 6.0）

```powershell
.\picbatch-cli.exe --help
```

### 方式二：pip 安装（需要 Python 3.9 及以上版本）

```bash
git clone https://github.com/lihanyang527-netizen/picbatch.git
cd picbatch
pip install -e .
```

## 快速开始

### 图形界面（推荐）

双击 `PicBatch.exe`（或运行 `picbatch gui`）打开桌面窗口：左侧选择功能，右侧填写参数、点击按钮执行，底部实时显示处理结果。

![图形界面示例](docs/demo-gui.png)

### Android App

把 `PicBatch-v0.5.0-android.apk` 拷到手机，点击安装（需允许安装未知来源应用）。打开后是一个完整的 App：

- 7 个功能与网页版完全一致，全部在手机本地处理，图片不上传
- 点“选择图片”调起系统相册，支持多选
- 处理结果保存到手机的 `下载/PicBatch/` 目录
- 无需联网、无需电脑，装好后随时可用

> App 用原生 WebView 加载内置的网页资源，源码在 Android 项目里（`MainActivity.java`）。

### 移动端网页版（手机浏览器）

![移动端示例](docs/demo-mobile.png)

**方式一：本地服务**（手机和电脑连同一个 Wi-Fi）

```bash
picbatch serve
```

终端会打印手机访问地址（如 `http://192.168.x.x:8765/`），手机浏览器打开即可使用。

**方式二：静态托管**（推荐长期使用）

把 `picbatch/web/` 目录作为静态站点部署（例如 GitHub Pages），手机浏览器直接访问，支持“添加到主屏幕”和离线使用（PWA）。

> 所有处理都在手机浏览器本地完成（Canvas），图片不会上传到任何服务器。

### 交互式菜单（终端里不带参数运行）

在终端里不带任何参数运行（或双击 `picbatch-cli.exe`）会进入文字版交互菜单，按编号选择功能；环境里安装了 PySide6 时会优先打开图形界面：

```
  PicBatch 图片批处理工具 v0.4.0
  ----------------------------------------

  1. 压缩图片
  2. 转换格式
  3. 添加水印
  4. 缩放 / 裁剪
  5. 重命名
  6. 查看图片信息
  7. 拼图（九宫格）
  0. 退出

  请输入功能编号:
```

### 批量压缩

```bash
picbatch compress ./photos -o ./compressed -q 75 --max-width 1920
```

```
  landscape.jpg  2.3 MB -> 412.0 KB  (-82%)
  portrait.png  5.1 MB -> 3.2 MB  (-37%)

完成：成功 2 个，失败 0 个
总大小：7.4 MB -> 3.6 MB，节省 3.8 MB（51%）
```

### 格式转换

```bash
picbatch convert ./photos -o ./webp -f webp -q 85
```

### 添加水印

```bash
picbatch watermark ./photos -o ./watermarked -t "© 2026 我的摄影" -p bottom-right --opacity 0.4
```

![水印效果示例](docs/demo-watermark.jpg)

### 缩放与裁剪

```bash
# 等比缩放到宽度 800
picbatch resize ./photos -o ./resized --width 800

# 填满 800x800 后居中裁剪（适合头像、封面）
picbatch resize ./photos -o ./square --width 800 --height 800 --fit cover
```

### 批量重命名

```bash
# 先预览，确认无误再执行
picbatch rename ./photos --pattern "photo_{index:03d}" --dry-run

# 按序号统一命名：photo_001.jpg、photo_002.jpg ...
picbatch rename ./photos --pattern "photo_{index:03d}"

# 按日期 + 序号命名：20261217_001.jpg
picbatch rename ./photos --pattern "{date}_{index:03d}" --sort date
```

### 查看图片信息

```bash
picbatch info ./photos
```

```
  01.jpg  JPEG  1920x1200  529.4 KB
  02.jpg  JPEG  1920x1200  506.1 KB

共 2 张图片，总大小 1.0 MB
```

### 拼图（九宫格）

```bash
# 9 张图拼成九宫格
picbatch collage ./photos -o nine-grid.jpg --columns 3 --cell-size 400 --gap 8
```

## 命令参考

### `picbatch compress`

| 参数 | 说明 | 默认值 |
| --- | --- | --- |
| `input` | 输入图片或目录（目录会递归处理） | 必填 |
| `-o, --output` | 输出目录 | `output` |
| `-q, --quality` | JPEG / WebP 压缩质量（1-100） | `85` |
| `--max-width` | 最大宽度，超过则等比缩小 | 不限制 |
| `--max-height` | 最大高度，超过则等比缩小 | 不限制 |
| `-f, --format` | 强制输出格式（jpg / png / webp） | 保持原格式 |

### `picbatch convert`

| 参数 | 说明 | 默认值 |
| --- | --- | --- |
| `input` | 输入图片或目录（目录会递归处理） | 必填 |
| `-o, --output` | 输出目录 | `output` |
| `-f, --format` | 目标格式（jpg / png / webp / bmp） | 必填 |
| `-q, --quality` | JPEG / WebP 输出质量（1-100） | `90` |

### `picbatch watermark`

| 参数 | 说明 | 默认值 |
| --- | --- | --- |
| `input` | 输入图片或目录（目录会递归处理） | 必填 |
| `-o, --output` | 输出目录 | `output` |
| `-t, --text` | 水印文字 | 必填 |
| `-p, --position` | 位置：`top-left` `top-center` `top-right` `center` `bottom-left` `bottom-center` `bottom-right` | `bottom-right` |
| `--opacity` | 不透明度（0-1） | `0.35` |
| `--font-size` | 字号，像素（默认按图片尺寸自动计算） | 自动 |
| `--color` | 文字颜色，十六进制 | `#ffffff` |

支持格式：JPG、PNG、WebP、BMP、GIF、TIFF。

### `picbatch resize`

| 参数 | 说明 | 默认值 |
| --- | --- | --- |
| `input` | 输入图片或目录（目录会递归处理） | 必填 |
| `-o, --output` | 输出目录 | `output` |
| `--width` | 目标宽度（像素） | 与 `--height` 至少填一个 |
| `--height` | 目标高度（像素） | 与 `--width` 至少填一个 |
| `--fit` | 同时指定宽高时的适配方式：`cover` 填满并居中裁剪、`contain` 完整放进目标框、`stretch` 直接拉伸 | `cover` |
| `-q, --quality` | JPEG / WebP 输出质量（1-100） | `88` |

只指定 `--width` 或 `--height` 时按原比例缩放，`--fit` 不生效。

### `picbatch rename`

| 参数 | 说明 | 默认值 |
| --- | --- | --- |
| `input` | 输入图片或目录（原地重命名，每个目录分别编号） | 必填 |
| `--pattern` | 命名模板，占位符：`{index}` 序号、`{name}` 原文件名、`{date}` 日期（YYYYMMDD） | `image_{index:03d}` |
| `--start` | 起始序号 | `1` |
| `--sort` | 排序方式：`name` / `date` / `size` | `name` |
| `--dry-run` | 只预览，不实际重命名 | 关闭 |

重命名会自动避让冲突：目标名已存在时追加 `-1`、`-2` 后缀；多个文件同名互换时不会互相覆盖。

### `picbatch info`

| 参数 | 说明 | 默认值 |
| --- | --- | --- |
| `input` | 输入图片或目录（目录会递归处理） | 必填 |

### `picbatch collage`

| 参数 | 说明 | 默认值 |
| --- | --- | --- |
| `input` | 输入图片或目录（目录会递归处理） | 必填 |
| `-o, --output` | 输出文件路径 | `collage.jpg` |
| `--columns` | 每行图片数 | `3` |
| `--cell-size` | 每格边长（像素），图片居中裁剪为正方形后放入 | `400` |
| `--gap` | 格子间距（像素） | `0` |
| `--background` | 背景色，十六进制 | `#ffffff` |
| `-q, --quality` | JPEG / WebP 输出质量（1-100） | `90` |

### `picbatch serve`

启动移动端网页服务（`picbatch/web/` 下的静态页面）。

| 参数 | 说明 | 默认值 |
| --- | --- | --- |
| `--host` | 监听地址 | `0.0.0.0`（局域网可访问） |
| `--port` | 端口 | `8765` |
| `--no-browser` | 启动后不自动打开浏览器 | 关闭 |

## 作为 Python 库使用

```python
from picbatch.core import add_watermark, batch_compress, make_collage

# 批量压缩
result = batch_compress("photos", "out", quality=80, max_width=1920)
print(f"成功 {result.ok_count} 个，节省 {result.saved_percent:.0f}%")

# 单张加水印
add_watermark("photo.jpg", "out.jpg", "© 2026", position="bottom-right", opacity=0.4)

# 拼九宫格
make_collage("photos", "nine-grid.jpg", columns=3, cell_size=400, gap=8)
```

## 开发

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev,gui]"    # 图形界面需要 PySide6
pytest
```

## 打包与发布

```bash
pip install -e ".[build]"

# 1) 构建 wheel / sdist 发布包（输出到 dist/）
python -m build

# 2) 打包命令行版 exe（输出 dist/picbatch-cli.exe）
pyinstaller --clean --noconfirm picbatch.spec

# 3) 打包图形界面版 exe（输出 dist/PicBatch.exe）
pyinstaller --clean --noconfirm picbatch-gui.spec
```

### 构建 Android App

需要 JDK 17 和 Android SDK（platform 35 / build-tools 35.0.0）。源码在 `android/`，用 Gradle wrapper 一键构建：

```bash
cd android
# 在 local.properties 里写 sdk.dir=你的SDK路径
gradlew assembleRelease
# 输出 android/app/build/outputs/apk/release/app-release.apk
```

未放置签名密钥 `android/keystore/picbatch.jks` 时，会用 debug 签名构建（同样可直接安装）。把 APK 拷到手机即可安装。

CI 会在每次推送时自动运行测试、构建 Python 发布包和 Windows exe（见 `.github/workflows/ci.yml`），构建产物可在 GitHub Actions 页面下载。

## License

[MIT](LICENSE)
