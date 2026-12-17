"""允许通过 `python -m picbatch` 运行，同时作为 PyInstaller 打包入口。

注意：这里必须用绝对导入（from picbatch.cli import main），
PyInstaller 会把本文件当作 __main__ 脚本执行，相对导入会失败。
"""

from picbatch.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
