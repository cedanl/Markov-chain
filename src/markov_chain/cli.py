"""Startcommando ``markov-chain``: opent de app in de browser."""

import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

APP_FILE = Path(__file__).parent / "app" / "main.py"
APP_PORT = 8501
# Npuls-huisstijl.
THEMA = {
    "primaryColor": "#3D68EC",
    "backgroundColor": "#FFFFFF",
    "secondaryBackgroundColor": "#F9FAFB",
    "textColor": "#000000",
    "font": "sans serif",
}


def main() -> int:
    url = f"http://localhost:{APP_PORT}"
    print(f"De app start op {url}. Stoppen: Ctrl+C in dit venster.")

    def _open() -> None:
        time.sleep(2)
        webbrowser.open(url)

    threading.Thread(target=_open, daemon=True).start()
    return subprocess.call(
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            str(APP_FILE),
            "--server.headless=true",
            f"--server.port={APP_PORT}",
            "--browser.gatherUsageStats=false",
            *[f"--theme.{k}={v}" for k, v in THEMA.items()],
        ]
    )


if __name__ == "__main__":
    sys.exit(main())
