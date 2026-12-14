"""Run Streamlit and its private FastAPI backend in one hosted service.

The public port belongs to Streamlit. FastAPI stays on loopback, and must
successfully load the model before the UI starts accepting visitors.
"""
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


def main():
    children = []
    stopping = threading.Event()
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, lambda *_: stopping.set())

    api_port = int(os.environ.get("INTERNAL_API_PORT", "8000"))
    public_port = int(os.environ.get("PORT", "10000"))
    if not (0 < api_port < 65536 and 0 < public_port < 65536) or api_port == public_port:
        raise ValueError("PORT and INTERNAL_API_PORT must be distinct valid TCP ports.")
    env = {**os.environ, "API_URL": f"http://127.0.0.1:{api_port}"}
    Path(env.get("BOSTON_DB_PATH", ROOT / "data/boston.db")).parent.mkdir(parents=True, exist_ok=True)

    def start(*args):
        child = subprocess.Popen([sys.executable, *args], cwd=ROOT, env=env)
        children.append(child)
        return child

    try:
        api = start("-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(api_port))
        deadline = time.monotonic() + 180
        while not stopping.is_set():
            if api.poll() is not None:
                raise RuntimeError(f"API exited during startup ({api.returncode}).")
            try:
                with urlopen(env["API_URL"] + "/predict/options", timeout=5) as response:
                    if response.status == 200:
                        break
            except (URLError, TimeoutError):
                pass
            if time.monotonic() >= deadline:
                raise RuntimeError("API/model did not become ready within 180 seconds.")
            stopping.wait(0.5)
        if stopping.is_set():
            return 0

        start("-m", "streamlit", "run", "app/streamlit_app.py",
              "--server.address", "0.0.0.0", "--server.port", str(public_port),
              "--server.headless", "true", "--browser.gatherUsageStats", "false")
        print(f"Cloud UI ready to start on port {public_port}; API/model readiness verified.", flush=True)
        while not stopping.wait(1):
            for child in children:
                if child.poll() is not None:
                    raise RuntimeError(f"Application process exited ({child.returncode}).")
        return 0
    finally:
        for child in reversed(children):
            if child.poll() is None:
                child.terminate()
        deadline = time.monotonic() + 10
        for child in reversed(children):
            try:
                child.wait(timeout=max(0.1, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError) as error:
        print(f"Cloud startup failed: {error}", file=sys.stderr, flush=True)
        sys.exit(1)
