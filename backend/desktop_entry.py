import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn


def _choose_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for_server(url: str, server_thread: threading.Thread) -> bool:
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline and server_thread.is_alive():
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                return response.status == 200
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.25)
    return False


def main() -> None:
    if getattr(sys, "frozen", False):
        bundle_dir = Path(sys._MEIPASS)
        os.environ.setdefault("MEDCONNECT_FRONTEND_DIST", str(bundle_dir / "frontend" / "dist"))

    from app.main import app

    port = int(os.environ.get("MEDCONNECT_PORT") or _choose_port())
    if not 1 <= port <= 65535:
        raise ValueError("MEDCONNECT_PORT must be between 1 and 65535.")
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host="127.0.0.1",
            port=port,
            log_level="warning",
            access_log=False,
        )
    )
    server_thread = threading.Thread(target=server.run, name="medconnect-api", daemon=True)
    server_thread.start()

    url = f"http://127.0.0.1:{port}/"
    if not _wait_for_server(f"http://127.0.0.1:{port}/api/health", server_thread):
        server.should_exit = True
        raise RuntimeError("MedConnect could not start. Check that the app data folder is writable.")

    if os.environ.get("MEDCONNECT_NO_BROWSER") != "1":
        webbrowser.open(url)
    print(f"MedConnect is running at {url}")
    print("Keep this window open while using MedConnect. Press Ctrl+C to stop.")
    try:
        while server_thread.is_alive():
            server_thread.join(timeout=0.5)
    except KeyboardInterrupt:
        server.should_exit = True
        server_thread.join(timeout=10)


if __name__ == "__main__":
    main()
