"""Start a local deployment, verify its health and exercise the rendered app."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

parser = argparse.ArgumentParser()
parser.add_argument("--port", type=int, default=8517)
parser.add_argument("--browser")
args = parser.parse_args()
url = f"http://127.0.0.1:{args.port}"
log_path = Path("generated/local-server.log")
command = [sys.executable, "-m", "streamlit", "run", "app.py",
           "--server.address", "127.0.0.1", "--server.port", str(args.port),
           "--server.headless", "true"]
with log_path.open("w", encoding="utf-8") as log:
    server = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                              env={**os.environ, "PYTHONUNBUFFERED": "1"},
                              stdin=subprocess.DEVNULL)
    try:
        for _ in range(50):
            if server.poll() is not None:
                raise RuntimeError(log_path.read_text(encoding="utf-8"))
            try:
                with urlopen(f"{url}/_stcore/health", timeout=2) as response:
                    assert response.read() == b"ok"
                break
            except URLError:
                time.sleep(.5)
        else:
            raise RuntimeError("Local server did not become healthy: " +
                               log_path.read_text(encoding="utf-8"))
        print(f"Healthy at {url}", flush=True)
        browser_args = ["--browser", args.browser] if args.browser else []
        subprocess.run([sys.executable, "browser_smoke.py", "--url", url, *browser_args],
                       check=True, timeout=240)
    finally:
        server.terminate()
        server.wait(timeout=10)
