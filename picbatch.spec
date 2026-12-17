# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：把 PicBatch 命令行版打成单文件 Windows 可执行程序。

用法（在项目根目录）：
    pip install -e ".[build]"
    pyinstaller --clean --noconfirm picbatch.spec

产物：dist/picbatch-cli.exe（不依赖 Python 环境，在终端里使用）
"""

import os

ROOT = SPECPATH  # noqa: F821 - SPECPATH 由 PyInstaller 注入，指向本文件所在目录

a = Analysis(
    [os.path.join(ROOT, "picbatch", "__main__.py")],
    pathex=[ROOT],
    binaries=[],
    datas=[
        # 移动端网页版页面（picbatch serve 使用）
        (os.path.join(ROOT, "picbatch", "web"), os.path.join("picbatch", "web")),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # 排除测试框架和图形界面库，保持命令行版体积小巧
    excludes=["pytest", "tkinter", "PySide6", "picbatch.gui"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="picbatch-cli",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
