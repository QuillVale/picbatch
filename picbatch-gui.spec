# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：把 PicBatch 图形界面打成单文件窗口程序。

用法（在项目根目录）：
    pip install -e ".[build]"
    pyinstaller --clean --noconfirm picbatch-gui.spec

产物：dist/PicBatch.exe（双击打开图形界面，不依赖 Python 环境）
"""

import os

ROOT = SPECPATH  # noqa: F821 - SPECPATH 由 PyInstaller 注入，指向本文件所在目录

a = Analysis(
    [os.path.join(ROOT, "picbatch", "gui_main.py")],
    pathex=[ROOT],
    binaries=[],
    datas=[
        # 应用图标等资源文件
        (os.path.join(ROOT, "picbatch", "assets"), os.path.join("picbatch", "assets")),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "tkinter"],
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
    name="PicBatch",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(ROOT, "picbatch", "assets", "icon.ico"),
)
