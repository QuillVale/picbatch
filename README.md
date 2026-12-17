# PicBatch

> 简单好用的图片批处理工具：批量压缩、格式转换、添加文字水印，一个命令搞定。

[![CI](https://github.com/<your-username>/picbatch/actions/workflows/ci.yml/badge.svg)](https://github.com/<your-username>/picbatch/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

## 特性

- **批量压缩**：自定义质量、限制最大宽高（等比缩放），显著减小图片体积
- **格式转换**：JPG / PNG / WebP / BMP 互转，透明通道自动处理（转 JPG 时自动垫白底，不会发黑）
- **文字水印**：7 种位置、自定义字号 / 颜色 / 不透明度，自带描边保证可读性
- **目录递归**：支持整个文件夹批量处理，保留原有目录结构
- **稳定可靠**：单张图片损坏不影响整批处理，结束时给出汇总统计
- **跨平台**：Windows / macOS / Linux，自动查找系统中文字体
- **零配置**：只有一个依赖（Pillow），命令行即装即用

## 安装

需要 Python 3.9 及以上版本。

```bash
git clone https://github.com/<your-username>/picbatch.git
cd picbatch
pip install -e .
```

## 快速开始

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

## 作为 Python 库使用

```python
from picbatch.core import add_watermark, batch_compress

# 批量压缩
result = batch_compress("photos", "out", quality=80, max_width=1920)
print(f"成功 {result.ok_count} 个，节省 {result.saved_percent:.0f}%")

# 单张加水印
add_watermark("photo.jpg", "out.jpg", "© 2026", position="bottom-right", opacity=0.4)
```

## 开发

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest
```

## License

[MIT](LICENSE)
