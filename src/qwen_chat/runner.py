import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.text import Text

console = Console()


def copy_to_clipboard(text: str) -> bool:
    """Copy text to system clipboard using available Linux/macOS/WSL utilities."""
    commands = [
        ["wl-copy"],
        ["xclip", "-selection", "clipboard"],
        ["xsel", "--clipboard", "--input"],
        ["pbcopy"],
        ["clip.exe"],
    ]
    for cmd in commands:
        if shutil.which(cmd[0]):
            try:
                subprocess.run(
                    cmd,
                    input=text.encode("utf-8"),
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return True
            except Exception:
                continue
    return False


def extract_code_blocks(text: str) -> list[tuple[str, str]]:
    """Return list of (language, code) tuples from fenced code blocks."""
    matches = re.findall(r"```([a-zA-Z0-9_+-]*)\n([\s\S]*?)```", text)
    return [(lang.strip().lower(), code.strip()) for lang, code in matches]


def run_code_block(lang: str, code: str) -> None:
    """Compile/execute a Python, C++, C, or Bash code block and print output."""
    lang = lang or "python"
    console.print(f"[cyan]▶ Executing {lang} code block...[/cyan]")
    start = time.monotonic()

    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            if lang in {"cpp", "c++", "cc", "cxx"}:
                src = tmp_path / "solution.cpp"
                bin_path = tmp_path / "solution"
                src.write_text(code, encoding="utf-8")
                comp = subprocess.run(
                    ["g++", "-O2", "-std=c++20", str(src), "-o", str(bin_path)],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if comp.returncode != 0:
                    console.print(
                        Panel(
                            Text(comp.stderr.strip() or "Compilation failed.", style="red"),
                            title="[bold red]✗ C++ Compilation Error[/bold red]",
                            border_style="red",
                        )
                    )
                    return
                proc = subprocess.run(
                    [str(bin_path)],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
            elif lang == "c":
                src = tmp_path / "solution.c"
                bin_path = tmp_path / "solution"
                src.write_text(code, encoding="utf-8")
                comp = subprocess.run(
                    ["gcc", "-O2", str(src), "-o", str(bin_path), "-lm"],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if comp.returncode != 0:
                    console.print(
                        Panel(
                            Text(comp.stderr.strip() or "Compilation failed.", style="red"),
                            title="[bold red]✗ C Compilation Error[/bold red]",
                            border_style="red",
                        )
                    )
                    return
                proc = subprocess.run(
                    [str(bin_path)],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
            elif lang in {"bash", "sh", "zsh", "shell"}:
                proc = subprocess.run(
                    ["bash", "-c", code],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
            elif lang in {"python", "py", "python3"}:
                proc = subprocess.run(
                    [sys.executable, "-c", code],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
            else:
                console.print(
                    f"[yellow]Unsupported language '{lang}' for /run (supports python, cpp, c, bash).[/yellow]"
                )
                return

            elapsed = time.monotonic() - start
            output_parts = []
            if proc.stdout:
                output_parts.append(proc.stdout.rstrip())
            if proc.stderr:
                output_parts.append(f"[stderr]\n{proc.stderr.rstrip()}")
            combined = "\n\n".join(output_parts) if output_parts else "(no output)"

            status_color = "green" if proc.returncode == 0 else "red"
            console.print(
                Panel(
                    Text(combined),
                    title=f"[bold {status_color}]Execution Output ({lang})[/bold {status_color}]",
                    subtitle=f"[dim]Exit: {proc.returncode} • ⏱ {elapsed:.2f}s[/dim]",
                    border_style=status_color,
                    padding=(0, 1),
                )
            )
    except subprocess.TimeoutExpired:
        console.print("[red]✗ Execution timed out (15s limit).[/red]")
    except Exception as exc:
        console.print(f"[red]✗ Execution failed: {exc}[/red]")


def expand_inline_file_mentions(user_text: str) -> str:
    """Expand @path/to/file mentions in user input into attached fenced code blocks."""
    pattern = re.compile(r"(?:^|(?<=\s))@([~/a-zA-Z0-9._/-]+)")
    attachments: list[str] = []

    for match in pattern.finditer(user_text):
        raw_path = match.group(1)
        resolved = Path(raw_path).expanduser()
        if resolved.is_file():
            try:
                content = resolved.read_text(encoding="utf-8", errors="replace")
                ext = resolved.suffix.lstrip(".") or "text"
                attachments.append(
                    f"\n\n### Attached File: `{resolved}`\n```{ext}\n{content}\n```"
                )
                console.print(f"[dim cyan]📎 Attached {resolved}[/dim cyan]")
            except Exception as exc:
                console.print(f"[yellow]⚠ Could not read {resolved}: {exc}[/yellow]")

    return user_text + "".join(attachments)
