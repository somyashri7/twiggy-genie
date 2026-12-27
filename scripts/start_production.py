"""Production process launcher for FastAPI and the authenticated FastMCP server."""

import os
import signal
import socket
import subprocess
import sys
import time


def _wait_for_port(host: str, port: int, timeout_seconds: float = 20.0) -> None:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.5)
            if sock.connect_ex((host, port)) == 0:
                return
        time.sleep(0.25)
    raise RuntimeError(f"MCP server did not open {host}:{port} within {timeout_seconds}s")


def main() -> int:
    api_port = os.getenv("PORT", "8000")
    mcp_host = os.getenv("MCP_HOST", "127.0.0.1")
    mcp_port = os.getenv("MCP_PORT", "8001")

    env = os.environ.copy()
    env.setdefault("API_URL", f"http://127.0.0.1:{api_port}")
    env.setdefault("ISSUER_URL", env["API_URL"])
    env.setdefault("MCP_URL", f"http://{mcp_host}:{mcp_port}/mcp")

    mcp_proc = subprocess.Popen(
        [sys.executable, "mcp_server/server.py"],
        env=env,
    )
    api_proc = None

    def _shutdown(_signum=None, _frame=None) -> None:
        for proc in (api_proc, mcp_proc):
            if proc is not None and proc.poll() is None:
                proc.terminate()

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    try:
        _wait_for_port(mcp_host, int(mcp_port))
        api_proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "main:app",
                "--host",
                "0.0.0.0",
                "--port",
                str(api_port),
            ],
            env=env,
        )

        while True:
            if api_proc.poll() is not None:
                _shutdown()
                return api_proc.returncode or 1
            if mcp_proc.poll() is not None:
                _shutdown()
                return mcp_proc.returncode or 1
            time.sleep(0.5)
    finally:
        _shutdown()
        for proc in (api_proc, mcp_proc):
            if proc is not None:
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
