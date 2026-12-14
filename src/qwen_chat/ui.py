import re
import shutil
import sys

from rich.console import Console, ConsoleOptions, Group, RenderResult
from rich.markdown import Markdown
from rich.panel import Panel
from rich.segment import Segment
from rich.style import Style
from rich.table import Table
from rich.text import Text

from .config import MODELS
from .math_fmt import format_math_for_terminal
from .server import is_port_open

console = Console()


class _PreRenderedLines:
    """Renderable wrapper around pre-wrapped Rich Segment lines."""

    def __init__(self, lines: list[list[Segment]]):
        self.lines = lines

    def __rich_console__(
        self, console: Console, options: ConsoleOptions
    ) -> RenderResult:
        for idx, line in enumerate(self.lines):
            yield from line
            if idx < len(self.lines) - 1:
                yield Segment.line()


def hard_clear_terminal() -> None:
    """Clear both the visible screen and the terminal scrollback buffer."""
    sys.stdout.write("\033[2J\033[3J\033[H")
    sys.stdout.flush()


def split_thinking_and_answer(raw_text: str) -> tuple[str, str]:
    think_parts: list[str] = []

    def _collect_think(match: re.Match) -> str:
        think_parts.append(match.group(1).strip())
        return ""

    cleaned = re.sub(r"<think>([\s\S]*?)</think>", _collect_think, raw_text)
    if "<think>" in cleaned:
        before, _, partial_think = cleaned.partition("<think>")
        think_parts.append(partial_think.strip())
        cleaned = before

    return "\n\n".join(p for p in think_parts if p), cleaned.strip()


def build_response_renderable(
    raw_text: str,
    use_math_formatter: bool = True,
    streaming: bool = False,
    model_label: str = "Qwen",
):
    thinking, answer = split_thinking_and_answer(raw_text)
    renderables = []

    if thinking:
        think_text = (
            format_math_for_terminal(thinking, streaming=streaming)
            if use_math_formatter
            else thinking
        )
        renderables.append(
            Panel(
                Markdown(think_text),
                title="[dim cyan]💭 Reasoning[/dim cyan]",
                border_style="dim cyan",
                padding=(0, 1),
            )
        )

    if answer:
        display_text = (
            format_math_for_terminal(answer, streaming=streaming)
            if use_math_formatter
            else answer
        )
        if streaming:
            display_text += " ▍"
        renderables.append(Markdown(display_text))
    elif streaming and not thinking:
        renderables.append(Text(f"{model_label} is thinking...", style="italic cyan"))

    return Group(*renderables) if renderables else Text("")


def build_live_streaming_panel(
    raw_text: str,
    use_math_formatter: bool,
    subtitle: str,
    model_label: str = "Qwen",
) -> Panel:
    """
    Build a streaming Panel guaranteed never to exceed the current terminal
    viewport height, preventing Rich cursor-up scrollback duplication.
    """
    term_cols, term_rows = shutil.get_terminal_size((80, 24))
    inner_width = max(12, term_cols - 4)
    max_content_lines = max(4, term_rows - 5)

    inner_renderable = build_response_renderable(
        raw_text,
        use_math_formatter=use_math_formatter,
        streaming=True,
        model_label=model_label,
    )

    render_opts = console.options.update_width(inner_width)
    lines = console.render_lines(inner_renderable, render_opts, pad=False, new_lines=False)

    if len(lines) > max_content_lines:
        kept = lines[-(max_content_lines - 1) :]
        hidden_count = len(lines) - len(kept)
        notice_text = (
            f"▲ … ({hidden_count} lines above — full output displayed on completion)"
        )[:inner_width]
        notice_line = [
            Segment(notice_text, Style(color="cyan", dim=True, italic=True))
        ]
        visible_lines = [notice_line] + kept
    else:
        visible_lines = lines

    return Panel(
        _PreRenderedLines(visible_lines),
        title=f"[bold cyan]{model_label}[/bold cyan]",
        subtitle=subtitle,
        border_style="cyan",
        padding=(0, 1),
    )


def format_duration(seconds_float: float) -> str:
    elapsed = int(seconds_float)
    if elapsed < 1:
        return f"{seconds_float:.1f}s"
    minutes, seconds = divmod(elapsed, 60)
    if minutes:
        return f"{minutes}m {seconds}s"
    return f"{seconds}s"


def format_panel_subtitle(meta: dict | None) -> str | None:
    if not meta:
        return None
    elapsed = meta.get("elapsed", 0.0)
    tok_s = meta.get("tok_s", 0.0)
    tokens = meta.get("tokens", 0)
    return (
        f"[dim]Thought for {format_duration(elapsed)} • "
        f"⚡ {tok_s:.1f} tok/s • ~{tokens} tokens[/dim]"
    )


def print_welcome_banner(
    active_model_key: str,
    temperature: float,
    math_enabled: bool,
    preset_name: str,
) -> None:
    active_cfg = MODELS[active_model_key]
    model_badges = []
    for k, cfg in MODELS.items():
        online = is_port_open(cfg["port"])
        dot = "[bold green]●[/bold green]" if online else "[dim red]○[/dim red]"
        if k == active_model_key:
            model_badges.append(
                f"{dot} [bold cyan underline]{cfg['label']}[/bold cyan underline] [dim](:{cfg['port']})[/dim]"
            )
        else:
            model_badges.append(
                f"{dot} [dim]{cfg['label']} (:{cfg['port']})[/dim]"
            )

    table = Table.grid(padding=(0, 2))
    table.add_column(style="bold cyan")
    table.add_column(style="white")
    table.add_row("Models:", "   ".join(model_badges))
    table.add_row(
        "Active:",
        f"[bold green]{active_cfg['label']}[/bold green] → {active_cfg['url']}  [dim]({active_cfg['path'].name})[/dim]",
    )
    table.add_row(
        "Config:",
        f"Preset: [bold]{preset_name}[/bold]  |  "
        f"Temp: {temperature}  |  Math Unicode: {'ON' if math_enabled else 'OFF'}",
    )
    table.add_row(
        "Controls:",
        "[bold green]Esc+Enter[/bold green] send  •  [bold green]Ctrl+G[/bold green] switch 4B/7B  •  "
        "[bold green]Ctrl+L[/bold green] redraw  •  [bold yellow]/model 4b|7b[/bold yellow]",
    )

    console.print(
        Panel(
            table,
            title="[bold cyan]✨ Qwen Dual-Model Local Terminal Chat (4B & 7B)[/bold cyan]",
            subtitle="[dim]Auto-resize protection active • Type '/model' to switch or 'exit' to leave[/dim]",
            border_style="cyan",
            padding=(0, 1),
        )
    )


def redraw_conversation(
    messages: list[dict],
    active_model_key: str,
    temperature: float,
    use_math_formatter: bool,
    preset_name: str,
    raw_mode_last: bool = False,
) -> None:
    """Clear screen + scrollback and re-render the entire chat at current width."""
    hard_clear_terminal()
    print_welcome_banner(active_model_key, temperature, use_math_formatter, preset_name)

    for idx, msg in enumerate(messages[1:], start=1):
        role = msg["role"]
        content = msg["content"]

        if role == "user":
            prompt_text = Text("\nYou ❯ ", style="bold green")
            prompt_text.append(content, style="white")
            console.print(prompt_text)
        elif role == "assistant":
            console.print()
            is_last = idx == len(messages) - 1
            meta = msg.get("meta") or {}
            msg_model_label = meta.get("model_label", MODELS[active_model_key]["label"])
            if is_last and raw_mode_last:
                console.print(
                    Panel(
                        Text(content),
                        title=f"[bold yellow]Raw Model Output ({msg_model_label})[/bold yellow]",
                        border_style="yellow",
                        padding=(0, 1),
                    )
                )
            else:
                console.print(
                    Panel(
                        build_response_renderable(
                            content,
                            use_math_formatter=use_math_formatter,
                            streaming=False,
                            model_label=msg_model_label,
                        ),
                        title=f"[bold cyan]{msg_model_label}[/bold cyan]",
                        subtitle=format_panel_subtitle(meta),
                        border_style="cyan",
                        padding=(0, 1),
                    )
                )


def print_help() -> None:
    help_table = Table(
        title="Available Commands & Shortcuts",
        border_style="cyan",
        header_style="bold cyan",
        show_lines=False,
    )
    help_table.add_column("Command", style="bold green", no_wrap=True)
    help_table.add_column("Description", style="white")

    commands_info = [
        ("/model [4b|7b]", "Switch to Qwen 4B (:8080) or Qwen 7B (:8081), or toggle if omitted"),
        ("/switch (or Ctrl+G)", "Quick-toggle active model between Qwen 4B and Qwen 7B"),
        ("/help", "Show this help table"),
        ("/redraw (or Ctrl+L)", "Re-render entire chat cleanly to current window size"),
        ("/clear", "Clear conversation history and reset screen"),
        ("/retry", "Regenerate the last assistant response with the active model"),
        ("/undo", "Remove the last user/assistant exchange"),
        ("/compact [n]", "Keep only the last n exchanges (default 4) to free context"),
        ("/copy [code [n]]", "Copy last reply, latest code block, or n-th code block"),
        ("/run [n]", "Compile & run the last (or n-th) Python/C++/C/Bash code block"),
        ("/file <path> [msg]", "Attach a local file to your prompt (or use @path inline)"),
        ("/preset [name]", "Switch system preset: default, cp, math, sys, concise"),
        ("/system [prompt]", "View or set a custom system prompt"),
        ("/temp <0.0-2.0>", "Set sampling temperature (e.g., /temp 0.3)"),
        ("/math", "Toggle automatic LaTeX-to-Unicode math formatting"),
        ("/raw", "Toggle raw unformatted LaTeX/Markdown view of the last reply"),
        ("/save [name]", "Save Markdown transcript & JSON session"),
        ("/load <name>", "Load a previously saved JSON session"),
        ("/sessions", "List saved JSON sessions"),
        ("/stats", "Show session token, speed, and context statistics"),
        ("exit / quit", "Exit the terminal chat"),
    ]
    for cmd, desc in commands_info:
        help_table.add_row(cmd, desc)

    console.print(help_table)
