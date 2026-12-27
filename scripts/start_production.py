"""Production process launcher for FastAPI and the authenticated FastMCP server."""

from collections import deque
from pathlib import Path
import math
import os
import signal
import socket
import subprocess
import sys
import threading
import time

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RECENT_OUTPUT_LINES = 50
DEFAULT_MCP_STARTUP_TIMEOUT_SECONDS = 120.0


def _parse_port(env_name: str, default: str) -> int:
    raw = (os.getenv(env_name) or default).strip()
    try:
        port = int(raw)
    except ValueError as exc:
        raise ValueError(f"{env_name} must be an integer port, got {raw!r}") from exc
    if not 1 <= port <= 65535:
        raise ValueError(f"{env_name} must be between 1 and 65535, got {port}")
    return port


def _parse_timeout_seconds(env_name: str, default: float) -> float:
    raw = (os.getenv(env_name) or str(default)).strip()
    try:
        timeout = float(raw)
    except ValueError as exc:
        raise ValueError(f"{env_name} must be a positive number of seconds, got {raw!r}") from exc
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError(f"{env_name} must be a positive finite number of seconds, got {timeout}")
    return timeout


def _probe_host(bind_host: str) -> str:
    if bind_host == "0.0.0.0":
        return "127.0.0.1"
    if bind_host == "::":
        return "::1"
    return bind_host


def _url_host(host: str) -> str:
    if ":" in host and not host.startswith("["):
        return f"[{host}]"
    return host


def _log(message: str) -> None:
    print(f"[launcher] {message}", flush=True)


class _ProcessOutputForwarder:
    """Streams a child process's combined stdout/stderr into container logs."""

    def __init__(self, label: str, proc: subprocess.Popen[str]) -> None:
        self.label = label
        self._proc = proc
        self._lines: deque[str] = deque(maxlen=RECENT_OUTPUT_LINES)
        self._lock = threading.Lock()
        self._thread = threading.Thread(
            target=self._pump,
            name=f"{label}-output-forwarder",
            daemon=True,
        )
        self._thread.start()

    def _pump(self) -> None:
        stream = self._proc.stdout
        if stream is None:
            return
        try:
            for line in stream:
                text = line.rstrip("\r\n")
                with self._lock:
                    self._lines.append(text)
                print(f"[{self.label}] {text}", flush=True)
        finally:
            try:
                stream.close()
            except OSError:
                pass

    def join(self, timeout: float = 2.0) -> None:
        self._thread.join(timeout=timeout)

    def recent_output(self) -> str:
        with self._lock:
            return "\n".join(self._lines).strip()


def _format_failure(
    label: str,
    summary: str,
    forwarder: _ProcessOutputForwarder | None,
) -> str:
    if forwarder is None:
        return summary
    recent = forwarder.recent_output()
    if not recent:
        return f"{summary}\nNo output was captured from {label}."
    return f"{summary}\nRecent {label} output:\n{recent}"


def _terminate_process(proc: subprocess.Popen[str] | None, timeout: float = 5.0) -> None:
    if proc is None:
        return
    if proc.poll() is None:
        proc.terminate()
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        try:
            proc.wait(timeout=2.0)
        except subprocess.TimeoutExpired:
            pass


def _wait_for_port(
    host: str,
    port: int,
    proc: subprocess.Popen[str],
    forwarder: _ProcessOutputForwarder,
    shutdown_event: threading.Event,
    timeout_seconds: float = DEFAULT_MCP_STARTUP_TIMEOUT_SECONDS,
) -> bool:
    """Wait until MCP accepts connections on host:port.

    Returns False if shutdown was requested before the port opened.
    Raises RuntimeError with the real exit code and recent logs on failure.
    """
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if shutdown_event.is_set():
            return False

        returncode = proc.poll()
        if returncode is not None:
            forwarder.join(timeout=2.0)
            raise RuntimeError(
                _format_failure(
                    "mcp",
                    f"MCP server exited during startup with code {returncode} "
                    f"before opening {host}:{port}",
                    forwarder,
                )
            )

        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            pass

        shutdown_event.wait(0.25)

    returncode = proc.poll()
    forwarder.join(timeout=2.0 if returncode is not None else 0.25)
    if returncode is not None:
        summary = (
            f"MCP server exited with code {returncode} "
            f"before opening {host}:{port} within {timeout_seconds}s"
        )
    else:
        summary = (
            f"MCP server is still running (pid={proc.pid}) but did not open "
            f"{host}:{port} within {timeout_seconds}s"
        )
    raise RuntimeError(_format_failure("mcp", summary, forwarder))


def main() -> int:
    api_port = _parse_port("PORT", "8000")
    mcp_host = (os.getenv("MCP_HOST") or "127.0.0.1").strip()
    mcp_port = _parse_port("MCP_PORT", "8001")
    mcp_startup_timeout = _parse_timeout_seconds(
        "MCP_STARTUP_TIMEOUT_SECONDS",
        DEFAULT_MCP_STARTUP_TIMEOUT_SECONDS,
    )
    probe_host = _probe_host(mcp_host)

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env["PORT"] = str(api_port)
    env["MCP_HOST"] = mcp_host
    env["MCP_PORT"] = str(mcp_port)
    if not env.get("API_URL", "").strip():
        env["API_URL"] = f"http://127.0.0.1:{api_port}"
    if not env.get("ISSUER_URL", "").strip():
        env["ISSUER_URL"] = env["API_URL"]
    if not env.get("MCP_URL", "").strip():
        env["MCP_URL"] = f"http://{_url_host(probe_host)}:{mcp_port}/mcp"

    mcp_cmd = [sys.executable, "-u", "-m", "mcp_server.server"]
    api_cmd = [
        sys.executable,
        "-u",
        "-m",
        "uvicorn",
        "main:app",
        "--host",
        "0.0.0.0",
        "--port",
        str(api_port),
    ]

    shutdown_event = threading.Event()
    received_signal: list[int] = []

    def _handle_signal(signum: int, _frame: object) -> None:
        if not received_signal:
            received_signal.append(signum)
        shutdown_event.set()

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    mcp_proc: subprocess.Popen[str] | None = None
    api_proc: subprocess.Popen[str] | None = None
    mcp_forwarder: _ProcessOutputForwarder | None = None
    api_forwarder: _ProcessOutputForwarder | None = None

    try:
        _log(
            f"Starting MCP server on {mcp_host}:{mcp_port} "
            f"(startup timeout={mcp_startup_timeout:.0f}s, cwd={PROJECT_ROOT})"
        )
        mcp_proc = subprocess.Popen(
            mcp_cmd,
            cwd=str(PROJECT_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            errors="replace",
        )
        mcp_forwarder = _ProcessOutputForwarder("mcp", mcp_proc)

        ready = _wait_for_port(
            probe_host,
            mcp_port,
            mcp_proc,
            mcp_forwarder,
            shutdown_event,
            timeout_seconds=mcp_startup_timeout,
        )
        if not ready:
            _log(f"Shutdown requested (signal {received_signal[0] if received_signal else 'unknown'}) before MCP became ready")
            return 0

        _log(f"MCP server is listening on {probe_host}:{mcp_port}")
        _log(f"Starting FastAPI server on 0.0.0.0:{api_port} (cwd={PROJECT_ROOT})")
        api_proc = subprocess.Popen(
            api_cmd,
            cwd=str(PROJECT_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            errors="replace",
        )
        api_forwarder = _ProcessOutputForwarder("api", api_proc)

        while not shutdown_event.is_set():
            api_code = api_proc.poll()
            if api_code is not None:
                api_forwarder.join(timeout=2.0)
                _log(
                    _format_failure(
                        "api",
                        f"FastAPI server exited unexpectedly with code {api_code}; shutting down MCP server",
                        api_forwarder,
                    )
                )
                return api_code if api_code != 0 else 1

            mcp_code = mcp_proc.poll()
            if mcp_code is not None:
                mcp_forwarder.join(timeout=2.0)
                _log(
                    _format_failure(
                        "mcp",
                        f"MCP server exited unexpectedly with code {mcp_code}; shutting down FastAPI server",
                        mcp_forwarder,
                    )
                )
                return mcp_code if mcp_code != 0 else 1

            shutdown_event.wait(0.25)

        _log(f"Received signal {received_signal[0] if received_signal else 'unknown'}; shutting down both servers")
        return 0
    finally:
        _terminate_process(api_proc)
        _terminate_process(mcp_proc)
        for forwarder in (api_forwarder, mcp_forwarder):
            if forwarder is not None:
                forwarder.join(timeout=2.0)


if __name__ == "__main__":
    raise SystemExit(main())
