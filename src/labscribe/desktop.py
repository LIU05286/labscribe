from __future__ import annotations

import json
import os
import sys
import threading
import webbrowser
from urllib.request import urlopen

from .console import create_console_server
from .runtime import ROOT, configure_runtime, user_data_dir


def _is_existing_console(url: str) -> bool:
    try:
        with urlopen(url + "/api/health", timeout=1.5) as response:
            payload = json.load(response)
        return payload.get("service") == "labscribe"
    except (OSError, ValueError, TypeError):
        return False


def main() -> int:
    configure_runtime()
    os.chdir(ROOT)
    data_dir = user_data_dir()
    logs = data_dir / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    log_handle = (logs / "desktop.log").open("a", encoding="utf-8", buffering=1)
    if sys.stdout is None:
        sys.stdout = log_handle
    if sys.stderr is None:
        sys.stderr = log_handle

    port = int(os.environ.get("LABSCRIBE_PORT", "8765"))
    kwargs = {
        "host": "127.0.0.1",
        "output_root": data_dir / "sessions",
        "video_dir": data_dir / "videos",
        "settings_path": data_dir / "settings.json",
        "board": "sunrise@10.42.0.111",
        "remote_dir": "labscribe",
        "config": "configs/board_video.toml",
    }
    try:
        server = create_console_server(port=port, **kwargs)
    except OSError:
        existing_url = f"http://127.0.0.1:{port}/"
        if _is_existing_console(existing_url):
            if os.environ.get("LABSCRIBE_NO_BROWSER") != "1":
                webbrowser.open(existing_url, new=1)
            return 0
        server = create_console_server(port=0, **kwargs)

    host, port = server.server_address
    url = f"http://{host}:{port}/"
    print(f"LabScribe console: {url}", flush=True)
    print(f"Portable data: {data_dir}", flush=True)
    if os.environ.get("LABSCRIBE_NO_BROWSER") != "1":
        threading.Timer(0.8, lambda: webbrowser.open(url, new=1)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
