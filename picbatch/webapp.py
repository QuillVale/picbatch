"""移动端网页服务：把 picbatch/web 下的页面通过本地 HTTP 服务提供给手机浏览器访问。"""

from __future__ import annotations

import socket
import sys
import threading
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def web_dir() -> Path:
    """定位移动端页面目录（开发环境从包目录读，PyInstaller 从解包目录读）。"""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        candidate = Path(base) / "picbatch" / "web"
        if candidate.is_dir():
            return candidate
    return Path(__file__).resolve().parent / "web"


class _WebHandler(SimpleHTTPRequestHandler):
    """静态文件处理器：静默默认日志，关闭缓存便于更新页面。"""

    def log_message(self, format, *args):  # noqa: A002 - 覆写基类签名
        pass

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()


def _is_usable_lan(ip: str) -> bool:
    """判断是否为适合手机访问的局域网地址（排除回环、代理虚拟网卡等）。"""
    if ip.startswith(("127.", "169.254.", "198.18.", "198.19.")):
        return False
    if ip.startswith("192.168.") or ip.startswith("10."):
        return True
    parts = ip.split(".")
    if len(parts) == 4 and parts[0] == "172":
        try:
            return 16 <= int(parts[1]) <= 31
        except ValueError:
            return False
    return False


def lan_ip() -> str:
    """获取本机局域网 IP（供手机访问）。优先真实局域网段，跳过代理/虚拟网卡。"""
    candidates: list[str] = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            candidates.append(info[4][0])
    except OSError:
        pass
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.connect(("8.8.8.8", 80))
            candidates.append(sock.getsockname()[0])
        finally:
            sock.close()
    except OSError:
        pass
    for ip in candidates:
        if _is_usable_lan(ip):
            return ip
    for ip in candidates:
        if not ip.startswith("127."):
            return ip
    return "127.0.0.1"


def create_server(host: str = "0.0.0.0", port: int = 8765) -> ThreadingHTTPServer:
    """创建移动端网页 HTTP 服务（测试时可传 port=0 使用随机端口）。"""
    directory = web_dir()
    if not (directory / "index.html").is_file():
        raise FileNotFoundError(f"找不到移动端页面: {directory}")
    handler = partial(_WebHandler, directory=str(directory))
    return ThreadingHTTPServer((host, port), handler)


def serve(host: str = "0.0.0.0", port: int = 8765, open_browser: bool = True) -> int:
    """启动服务并阻塞，打印电脑和手机访问地址。"""
    try:
        server = create_server(host, port)
    except OSError as exc:
        print(f"错误：无法监听 {host}:{port}（{exc}）。可以换一个端口，例如 --port 8766")
        return 1

    actual_port = server.server_address[1]
    local_url = f"http://127.0.0.1:{actual_port}/"
    phone_url = f"http://{lan_ip()}:{actual_port}/"

    print()
    print("  PicBatch 移动端网页服务已启动")
    print("  " + "-" * 42)
    print(f"  电脑访问：{local_url}")
    print(f"  手机访问：{phone_url}   （手机和电脑连同一个 Wi-Fi）")
    print("  按 Ctrl+C 停止服务")
    print()

    if open_browser:
        threading.Timer(0.6, webbrowser.open, [local_url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  已停止服务。")
    finally:
        server.server_close()
    return 0
