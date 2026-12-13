import atexit
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

from rich.console import Console

from .config import MODELS

console = Console()
_SPAWNED_SERVERS: dict[str, subprocess.Popen] = {}


def is_port_open(port: int, host: str = "127.0.0.1", timeout: float = 0.25) -> bool:
    """Check whether a local llama-server port is accepting connections."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def ensure_model_server(model_key: str) -> bool:
    """
    Verify the selected model's llama-server port is online.
    Spawn llama-server in the background if the port is not already listening.
    """
    cfg = MODELS[model_key]
    port = cfg["port"]
    if is_port_open(port):
        return True

    gguf_path: Path = cfg["path"]
    if not shutil.which("llama-server"):
        console.print(
            f"[red]✗ Port {port} is offline and 'llama-server' was not found in PATH.[/red]"
        )
        return False

    if not gguf_path.is_file():
        console.print(
            f"[red]✗ Model file not found at:[/red] {gguf_path}"
        )
        return False

    log_path = Path(tempfile.gettempdir()) / f"llama_server_{model_key}.log"
    console.print(
        f"[cyan]⚙ Starting {cfg['label']} ({gguf_path.name}) on port {port}...[/cyan]"
    )
    log_file = open(log_path, "w", encoding="utf-8")
    proc = subprocess.Popen(
        [
            "llama-server",
            "-m", str(gguf_path),
            "--alias", cfg["alias"],
            "--port", str(port),
            "-ngl", "99",
            "-np", "1",
            "-c", "8192",
        ],
        stdout=log_file,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    _SPAWNED_SERVERS[model_key] = proc

    deadline = time.monotonic() + 25.0
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            console.print(
                f"[red]✗ llama-server exited early. Check log: {log_path}[/red]"
            )
            return False
        if is_port_open(port):
            try:
                with urllib.request.urlopen(cfg["health_url"], timeout=1.0) as resp:
                    if resp.status == 200:
                        console.print(f"[green]✓ {cfg['label']} is ready on port {port}.[/green]")
                        return True
            except Exception:
                pass
        time.sleep(0.4)

    console.print(
        f"[yellow]⚠ Server on port {port} is still loading weights (log: {log_path}).[/yellow]"
    )
    return is_port_open(port)


@atexit.register
def cleanup_spawned_servers() -> None:
    for proc in _SPAWNED_SERVERS.values():
        if proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass
