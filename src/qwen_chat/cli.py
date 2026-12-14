import asyncio
import json
import os
import re
import shutil
import signal
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

from prompt_toolkit import PromptSession
from prompt_toolkit.application import run_in_terminal
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.history import FileHistory
from prompt_toolkit.key_binding import KeyBindings
from rich.live import Live
from rich.panel import Panel
from rich.text import Text

from .config import (
    DEFAULT_MODEL_KEY,
    HISTORY_FILE,
    MODELS,
    SAVE_DIR,
    SESSION_DIR,
    SYSTEM_PRESETS,
)
from .math_fmt import format_math_for_terminal
from .runner import (
    copy_to_clipboard,
    expand_inline_file_mentions,
    extract_code_blocks,
    run_code_block,
)
from .server import ensure_model_server, is_port_open
from .ui import (
    build_live_streaming_panel,
    build_response_renderable,
    console,
    format_duration,
    format_panel_subtitle,
    print_help,
    redraw_conversation,
    split_thinking_and_answer,
)


def main() -> None:
    active_model_key = DEFAULT_MODEL_KEY
    active_preset = "default"
    system_prompt = SYSTEM_PRESETS[active_preset]
    temperature = 0.7
    use_math_formatter = True
    raw_mode_last = False

    messages: list[dict] = [{"role": "system", "content": system_prompt}]
    session_stats = {
        "turns": 0,
        "total_tokens": 0,
        "total_time": 0.0,
    }

    last_term_size = shutil.get_terminal_size((80, 24))

    def do_full_redraw():
        nonlocal last_term_size
        last_term_size = shutil.get_terminal_size((80, 24))
        redraw_conversation(
            messages,
            active_model_key,
            temperature,
            use_math_formatter,
            active_preset,
            raw_mode_last=raw_mode_last,
        )

    def switch_active_model(target_key: str | None = None):
        nonlocal active_model_key
        if not target_key:
            target_key = "7b" if active_model_key == "4b" else "4b"
        target_key = target_key.lower().replace("qwen-", "").replace("qwen", "").strip()
        if target_key not in MODELS:
            console.print(
                f"[red]Unknown model '{target_key}'. Available models: 4b, 7b[/red]"
            )
            return
        active_model_key = target_key
        cfg = MODELS[active_model_key]
        do_full_redraw()
        status = "ONLINE" if is_port_open(cfg["port"]) else "OFFLINE (will auto-start on send)"
        console.print(
            f"[bold green]✓ Switched active model to {cfg['label']}[/bold green] "
            f"[dim](port {cfg['port']} • {cfg['path'].name} • {status})[/dim]"
        )

    do_full_redraw()

    bindings = KeyBindings()

    @bindings.add("enter")
    def _(event):
        text = event.current_buffer.text.strip()
        if "\n" not in event.current_buffer.text and (
            text.startswith("/") or text.lower() in {"exit", "quit"}
        ):
            event.current_buffer.validate_and_handle()
        else:
            event.current_buffer.insert_text("\n")

    @bindings.add("escape", "enter")
    def _(event):
        event.current_buffer.validate_and_handle()

    @bindings.add("c-l")
    def _(event):
        run_in_terminal(do_full_redraw)

    @bindings.add("c-g")
    def _(event):
        run_in_terminal(lambda: switch_active_model(None))

    slash_completer = WordCompleter(
        [
            "/model", "/model 4b", "/model 7b", "/switch",
            "/help", "/redraw", "/clear", "/retry", "/undo", "/compact",
            "/copy", "/copy code", "/run", "/file", "/preset",
            "/preset default", "/preset cp", "/preset math", "/preset sys", "/preset concise",
            "/math", "/raw", "/system", "/temp", "/save", "/load", "/sessions", "/stats",
            "exit", "quit",
        ],
        ignore_case=True,
        sentence=True,
    )

    try:
        HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
        history = FileHistory(str(HISTORY_FILE))
    except Exception:
        history = None

    session = PromptSession(history=history, completer=slash_completer)

    stop_resize_watch = asyncio.Event()
    resize_task: asyncio.Task | None = None

    async def _prompt_resize_watcher():
        nonlocal last_term_size
        pending_size = None
        while not stop_resize_watch.is_set():
            await asyncio.sleep(0.08)
            if stop_resize_watch.is_set():
                break
            cur_size = shutil.get_terminal_size((80, 24))
            if cur_size != last_term_size:
                if pending_size != cur_size:
                    pending_size = cur_size
                    continue
                last_term_size = cur_size
                pending_size = None
                await run_in_terminal(do_full_redraw)

    def _start_prompt_watcher():
        nonlocal resize_task, last_term_size
        last_term_size = shutil.get_terminal_size((80, 24))
        try:
            loop = asyncio.get_running_loop()
            stop_resize_watch.clear()
            resize_task = loop.create_task(_prompt_resize_watcher())
        except RuntimeError:
            resize_task = None

    def _stop_prompt_watcher():
        nonlocal resize_task
        stop_resize_watch.set()
        if resize_task is not None:
            resize_task.cancel()
            resize_task = None

    while True:
        try:
            active_label = MODELS[active_model_key]["label"]
            try:
                user_input = session.prompt(
                    [
                        ("bold green", "\nYou "),
                        ("bold cyan", f"[{active_label}]"),
                        ("bold green", " ❯ "),
                    ],
                    multiline=True,
                    key_bindings=bindings,
                    pre_run=_start_prompt_watcher,
                ).strip()
            finally:
                _stop_prompt_watcher()

            if user_input.lower() in {"exit", "quit", "/exit", "/quit"}:
                console.print("[yellow]Goodbye![/yellow]")
                break

            if not user_input:
                continue

            if user_input.startswith("/"):
                parts = user_input.split(maxsplit=1)
                cmd = parts[0].lower()
                arg = parts[1].strip() if len(parts) > 1 else ""

                if cmd in {"/model", "/m", "/switch"}:
                    switch_active_model(arg if arg else None)
                    continue

                if cmd == "/help":
                    print_help()
                    continue

                if cmd == "/redraw":
                    do_full_redraw()
                    continue

                if cmd == "/clear":
                    messages = [{"role": "system", "content": system_prompt}]
                    raw_mode_last = False
                    do_full_redraw()
                    console.print("[green]✓ Conversation history cleared.[/green]")
                    continue

                if cmd == "/math":
                    use_math_formatter = not use_math_formatter
                    raw_mode_last = False
                    do_full_redraw()
                    state = "ENABLED" if use_math_formatter else "DISABLED"
                    console.print(f"[cyan]✓ LaTeX-to-Unicode math formatting {state}.[/cyan]")
                    continue

                if cmd == "/raw":
                    if len(messages) > 1 and messages[-1]["role"] == "assistant":
                        raw_mode_last = not raw_mode_last
                        do_full_redraw()
                    else:
                        console.print("[yellow]No assistant response to display yet.[/yellow]")
                    continue

                if cmd == "/undo":
                    if len(messages) >= 3 and messages[-1]["role"] == "assistant":
                        messages.pop()
                        messages.pop()
                        raw_mode_last = False
                        do_full_redraw()
                        console.print("[yellow]✓ Removed last exchange.[/yellow]")
                    else:
                        console.print("[yellow]Nothing to undo.[/yellow]")
                    continue

                if cmd == "/compact":
                    keep_turns = 4
                    if arg.isdigit() and int(arg) > 0:
                        keep_turns = int(arg)
                    keep_msgs = keep_turns * 2
                    if len(messages) - 1 > keep_msgs:
                        removed = (len(messages) - 1) - keep_msgs
                        messages = [messages[0]] + messages[-keep_msgs:]
                        do_full_redraw()
                        console.print(
                            f"[green]✓ Compacted history (removed {removed} older messages, kept last {keep_turns} turns).[/green]"
                        )
                    else:
                        console.print("[yellow]History is already compact.[/yellow]")
                    continue

                if cmd == "/copy":
                    if len(messages) < 2 or messages[-1]["role"] != "assistant":
                        console.print("[yellow]No assistant response to copy.[/yellow]")
                        continue
                    last_reply = messages[-1]["content"]
                    arg_parts = arg.lower().split()
                    if arg_parts and arg_parts[0] == "code":
                        blocks = extract_code_blocks(last_reply)
                        if not blocks:
                            console.print("[yellow]No fenced code block found in the last reply.[/yellow]")
                            continue
                        idx = -1
                        if len(arg_parts) > 1 and arg_parts[1].isdigit():
                            req_idx = int(arg_parts[1]) - 1
                            if 0 <= req_idx < len(blocks):
                                idx = req_idx
                            else:
                                console.print(
                                    f"[yellow]Code block #{arg_parts[1]} not found (total: {len(blocks)}).[/yellow]"
                                )
                                continue
                        target_text = blocks[idx][1]
                        label = f"Code block #{idx + 1 if idx >= 0 else len(blocks)}"
                    else:
                        clean_ans = split_thinking_and_answer(last_reply)[1]
                        target_text = (
                            format_math_for_terminal(clean_ans)
                            if use_math_formatter
                            else clean_ans
                        )
                        label = "Last response"

                    if copy_to_clipboard(target_text):
                        console.print(f"[green]✓ {label} copied to clipboard.[/green]")
                    else:
                        console.print(
                            "[yellow]Clipboard utility not found (install wl-clipboard or xclip).[/yellow]"
                        )
                    continue

                if cmd == "/run":
                    if len(messages) < 2 or messages[-1]["role"] != "assistant":
                        console.print("[yellow]No assistant response containing code to run.[/yellow]")
                        continue
                    blocks = extract_code_blocks(messages[-1]["content"])
                    if not blocks:
                        console.print("[yellow]No fenced code block found in the last reply.[/yellow]")
                        continue
                    idx = -1
                    if arg.isdigit():
                        req_idx = int(arg) - 1
                        if 0 <= req_idx < len(blocks):
                            idx = req_idx
                        else:
                            console.print(
                                f"[yellow]Code block #{arg} not found (total: {len(blocks)}).[/yellow]"
                            )
                            continue
                    lang, code = blocks[idx]
                    run_code_block(lang, code)
                    continue

                if cmd == "/preset":
                    key = arg.lower()
                    if not key or key not in SYSTEM_PRESETS:
                        avail = ", ".join(SYSTEM_PRESETS.keys())
                        console.print(
                            f"[cyan]Active preset:[/cyan] [bold]{active_preset}[/bold]\n"
                            f"[cyan]Available presets:[/cyan] {avail}"
                        )
                        continue
                    active_preset = key
                    system_prompt = SYSTEM_PRESETS[key]
                    messages[0] = {"role": "system", "content": system_prompt}
                    do_full_redraw()
                    console.print(f"[green]✓ Switched system preset to '{active_preset}'.[/green]")
                    continue

                if cmd == "/system":
                    if not arg:
                        console.print(f"[cyan]Current system prompt:[/cyan] {system_prompt}")
                    else:
                        active_preset = "custom"
                        system_prompt = arg
                        messages[0] = {"role": "system", "content": system_prompt}
                        do_full_redraw()
                        console.print("[green]✓ Custom system prompt updated.[/green]")
                    continue

                if cmd == "/temp":
                    try:
                        val = float(arg)
                        if not 0.0 <= val <= 2.0:
                            raise ValueError
                        temperature = val
                        do_full_redraw()
                        console.print(f"[green]✓ Temperature set to {temperature}.[/green]")
                    except ValueError:
                        console.print("[red]Usage: /temp <number between 0.0 and 2.0>[/red]")
                    continue

                if cmd == "/save":
                    SAVE_DIR.mkdir(parents=True, exist_ok=True)
                    SESSION_DIR.mkdir(parents=True, exist_ok=True)
                    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    base_name = arg if arg else f"qwen_chat_{stamp}"
                    base_name = re.sub(r"\.(md|json)$", "", base_name)

                    md_path = SAVE_DIR / f"{base_name}.md"
                    json_path = SESSION_DIR / f"{base_name}.json"

                    lines = [f"# Qwen Chat Transcript ({datetime.now():%Y-%m-%d %H:%M})\n"]
                    for msg in messages:
                        role = msg["role"].capitalize()
                        if msg["role"] == "assistant":
                            role = (msg.get("meta") or {}).get("model_label", "Assistant")
                        body = msg["content"]
                        if msg["role"] == "assistant" and use_math_formatter:
                            body = format_math_for_terminal(body)
                        lines.append(f"## {role}\n\n{body}\n")
                    md_path.write_text("\n".join(lines), encoding="utf-8")

                    session_payload = {
                        "model": active_model_key,
                        "preset": active_preset,
                        "temperature": temperature,
                        "messages": messages,
                    }
                    json_path.write_text(
                        json.dumps(session_payload, indent=2, ensure_ascii=False),
                        encoding="utf-8",
                    )
                    console.print(
                        f"[green]✓ Saved Markdown to {md_path}\n"
                        f"✓ Saved reloadable session to {json_path.name} (use '/load {base_name}')[/green]"
                    )
                    continue

                if cmd == "/sessions":
                    SESSION_DIR.mkdir(parents=True, exist_ok=True)
                    files = sorted(SESSION_DIR.glob("*.json"), key=os.path.getmtime, reverse=True)
                    if not files:
                        console.print("[yellow]No saved sessions found.[/yellow]")
                    else:
                        console.print("[cyan]Saved Sessions:[/cyan]")
                        for f in files[:15]:
                            console.print(f"  • [bold green]{f.stem}[/bold green]  [dim]({f})[/dim]")
                    continue

                if cmd == "/load":
                    if not arg:
                        console.print("[red]Usage: /load <session_name>[/red]")
                        continue
                    base_name = re.sub(r"\.json$", "", arg)
                    json_path = SESSION_DIR / f"{base_name}.json"
                    if not json_path.is_file():
                        console.print(f"[red]Session '{base_name}' not found in {SESSION_DIR}[/red]")
                        continue
                    try:
                        loaded = json.loads(json_path.read_text(encoding="utf-8"))
                        messages = loaded.get("messages", messages)
                        loaded_model = loaded.get("model", active_model_key)
                        if loaded_model in MODELS:
                            active_model_key = loaded_model
                        active_preset = loaded.get("preset", active_preset)
                        temperature = loaded.get("temperature", temperature)
                        system_prompt = messages[0]["content"]
                        raw_mode_last = False
                        do_full_redraw()
                        console.print(f"[green]✓ Loaded session '{base_name}'.[/green]")
                    except Exception as exc:
                        console.print(f"[red]Failed to load session: {exc}[/red]")
                    continue

                if cmd == "/stats":
                    avg_speed = (
                        session_stats["total_tokens"] / session_stats["total_time"]
                        if session_stats["total_time"] > 0
                        else 0.0
                    )
                    approx_ctx_chars = sum(len(m.get("content", "")) for m in messages)
                    console.print(
                        f"[cyan]Active Model:[/cyan] {MODELS[active_model_key]['label']}  |  "
                        f"[cyan]Turns:[/cyan] {session_stats['turns']}  |  "
                        f"[cyan]Messages:[/cyan] {len(messages) - 1}  |  "
                        f"[cyan]Context size:[/cyan] ~{approx_ctx_chars // 4} tokens  |  "
                        f"[cyan]Generated:[/cyan] {session_stats['total_tokens']} tok  |  "
                        f"[cyan]Avg speed:[/cyan] {avg_speed:.1f} tok/s"
                    )
                    continue

                if cmd == "/file":
                    if not arg:
                        console.print("[red]Usage: /file <path> [optional prompt][/red]")
                        continue
                    file_parts = arg.split(maxsplit=1)
                    f_path = Path(file_parts[0]).expanduser()
                    extra_prompt = file_parts[1] if len(file_parts) > 1 else "Please analyze this file."
                    if not f_path.is_file():
                        console.print(f"[red]File not found: {f_path}[/red]")
                        continue
                    try:
                        f_content = f_path.read_text(encoding="utf-8", errors="replace")
                        ext = f_path.suffix.lstrip(".") or "text"
                        user_input = (
                            f"{extra_prompt}\n\n### File: `{f_path}`\n```{ext}\n{f_content}\n```"
                        )
                        console.print(f"[dim cyan]📎 Attached {f_path} ({len(f_content)} chars)[/dim cyan]")
                        messages.append({"role": "user", "content": user_input})
                    except Exception as exc:
                        console.print(f"[red]Could not read file: {exc}[/red]")
                        continue

                elif cmd == "/retry":
                    if len(messages) >= 2 and messages[-1]["role"] == "assistant":
                        messages.pop()
                        raw_mode_last = False
                        do_full_redraw()
                    else:
                        console.print("[yellow]No previous response to retry.[/yellow]")
                        continue
                else:
                    console.print(
                        f"[yellow]Unknown command '{cmd}'. Type /help for available commands.[/yellow]"
                    )
                    continue
            else:
                expanded_input = expand_inline_file_mentions(user_input)
                raw_mode_last = False
                messages.append({"role": "user", "content": expanded_input})

            current_cfg = MODELS[active_model_key]
            current_label = current_cfg["label"]
            current_url = current_cfg["url"]

            ensure_model_server(active_model_key)

            api_messages = [{"role": m["role"], "content": m["content"]} for m in messages]
            payload = {
                "model": current_cfg["alias"],
                "messages": api_messages,
                "temperature": temperature,
                "stream": True,
            }

            request = urllib.request.Request(
                current_url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )

            collected_message = ""
            chunk_count = 0
            start_time = time.monotonic()
            last_render_time = 0.0
            stream_resized = False
            stream_term_size = shutil.get_terminal_size((80, 24))

            prev_sigwinch = signal.getsignal(signal.SIGWINCH)

            def _on_stream_sigwinch(signum, frame):
                nonlocal stream_resized
                stream_resized = True

            signal.signal(signal.SIGWINCH, _on_stream_sigwinch)
            console.print()

            try:
                with Live(
                    build_live_streaming_panel(
                        "",
                        use_math_formatter=use_math_formatter,
                        subtitle=f"[dim]Connecting to {current_label} (:{current_cfg['port']})...[/dim]",
                        model_label=current_label,
                    ),
                    console=console,
                    auto_refresh=False,
                    transient=True,
                    vertical_overflow="crop",
                ) as live:
                    live.refresh()

                    def _handle_midstream_resize(current_subtitle: str):
                        nonlocal stream_resized, stream_term_size, last_term_size
                        time.sleep(0.04)
                        stream_resized = False
                        stream_term_size = shutil.get_terminal_size((80, 24))
                        last_term_size = stream_term_size
                        if hasattr(live, "_live_render"):
                            live._live_render._shape = None
                        redraw_conversation(
                            messages,
                            active_model_key,
                            temperature,
                            use_math_formatter,
                            active_preset,
                        )
                        console.print()
                        live.update(
                            build_live_streaming_panel(
                                collected_message,
                                use_math_formatter=use_math_formatter,
                                subtitle=current_subtitle,
                                model_label=current_label,
                            ),
                            refresh=True,
                        )

                    with urllib.request.urlopen(request, timeout=600) as response:
                        for raw_line in response:
                            cur_size = shutil.get_terminal_size((80, 24))
                            if stream_resized or cur_size != stream_term_size:
                                elapsed_now = max(time.monotonic() - start_time, 0.001)
                                tok_s = chunk_count / elapsed_now
                                sub = f"[dim]⏱ {format_duration(elapsed_now)} • ⚡ {tok_s:.1f} tok/s[/dim]"
                                _handle_midstream_resize(sub)

                            line = raw_line.decode("utf-8", errors="replace").strip()
                            if not line.startswith("data: "):
                                continue

                            data_str = line[6:]
                            if data_str == "[DONE]":
                                break

                            try:
                                chunk = json.loads(data_str)
                            except json.JSONDecodeError:
                                continue

                            choices = chunk.get("choices", [])
                            if not choices:
                                continue

                            delta = choices[0].get("delta", {})
                            content = delta.get("content", "")
                            reasoning = delta.get("reasoning_content", "")

                            if reasoning:
                                if not collected_message.startswith("<think>"):
                                    collected_message = "<think>" + collected_message
                                collected_message += reasoning
                                chunk_count += 1
                            elif content:
                                if (
                                    collected_message.startswith("<think>")
                                    and "</think>" not in collected_message
                                ):
                                    collected_message += "</think>\n\n"
                                collected_message += content
                                chunk_count += 1

                            if reasoning or content:
                                now = time.monotonic()
                                if now - last_render_time >= 0.065 or content.endswith("\n"):
                                    last_render_time = now
                                    elapsed_now = max(now - start_time, 0.001)
                                    tok_s = chunk_count / elapsed_now
                                    sub = f"[dim]⏱ {format_duration(elapsed_now)} • ⚡ {tok_s:.1f} tok/s[/dim]"

                                    cur_size = shutil.get_terminal_size((80, 24))
                                    if stream_resized or cur_size != stream_term_size:
                                        _handle_midstream_resize(sub)
                                    else:
                                        live.update(
                                            build_live_streaming_panel(
                                                collected_message,
                                                use_math_formatter=use_math_formatter,
                                                subtitle=sub,
                                                model_label=current_label,
                                            ),
                                            refresh=True,
                                        )

                elapsed = max(time.monotonic() - start_time, 0.001)
                tok_s = chunk_count / elapsed
                meta = {
                    "elapsed": elapsed,
                    "tok_s": tok_s,
                    "tokens": chunk_count,
                    "model_key": active_model_key,
                    "model_label": current_label,
                }
                messages.append(
                    {
                        "role": "assistant",
                        "content": collected_message,
                        "meta": meta,
                    }
                )
                session_stats["turns"] += 1
                session_stats["total_tokens"] += chunk_count
                session_stats["total_time"] += elapsed

                if stream_resized or shutil.get_terminal_size((80, 24)) != stream_term_size:
                    do_full_redraw()
                else:
                    console.print(
                        Panel(
                            build_response_renderable(
                                collected_message,
                                use_math_formatter=use_math_formatter,
                                streaming=False,
                                model_label=current_label,
                            ),
                            title=f"[bold cyan]{current_label}[/bold cyan]",
                            subtitle=format_panel_subtitle(meta),
                            border_style="cyan",
                            padding=(0, 1),
                        )
                    )

            except KeyboardInterrupt:
                console.print("\n[yellow]⚠ Generation interrupted by user.[/yellow]")
                if collected_message:
                    elapsed = max(time.monotonic() - start_time, 0.001)
                    meta = {
                        "elapsed": elapsed,
                        "tok_s": chunk_count / elapsed,
                        "tokens": chunk_count,
                        "model_key": active_model_key,
                        "model_label": current_label,
                    }
                    messages.append(
                        {
                            "role": "assistant",
                            "content": collected_message,
                            "meta": meta,
                        }
                    )
                    do_full_redraw()
                    console.print("[yellow]⚠ Partial response retained.[/yellow]")
                else:
                    messages.pop()
                continue

            except urllib.error.URLError as error:
                console.print(
                    f"[bold red]Connection to {current_label} failed:[/bold red] {error}\n"
                    f"[dim]Make sure llama-server is running on {current_url} ({current_cfg['path']})[/dim]"
                )
                if not collected_message:
                    messages.pop()
                continue

            except Exception as error:
                if collected_message:
                    messages.append(
                        {
                            "role": "assistant",
                            "content": collected_message,
                            "meta": {"model_label": current_label},
                        }
                    )
                    do_full_redraw()
                    console.print("[yellow]Generation stopped; partial response retained.[/yellow]")
                else:
                    messages.pop()
                console.print(f"[red]Request failed: {error}[/red]")
                continue

            finally:
                signal.signal(signal.SIGWINCH, prev_sigwinch)
                last_term_size = shutil.get_terminal_size((80, 24))

        except (KeyboardInterrupt, EOFError):
            console.print("\n[yellow]Exiting chat.[/yellow]")
            break
