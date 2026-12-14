# LocalLLM

A terminal chat client and launcher for running dual local Qwen models (`Qwen 4B` on port `8080` and `Qwen 7B` on port `8081`) backed by `llama.cpp` (`llama-server`).

## Features

- **Dual-Model Switching:** Toggle between Qwen 4B (`:8080`) and Qwen 7B (`:8081`) with `Ctrl+G` or `/model 4b|7b`, with automatic server startup if a target port is offline.
- **Live Streaming & Viewport Redraws:** Streams reasoning (`<think>`) and answer blocks in Rich panels with viewport height clamping and `Ctrl+L` / `/redraw` terminal redraw support.
- **LaTeX-to-Unicode Math Formatting:** Converts math expressions into Unicode for readable terminal output, with `/math` toggle and `/raw` raw-output inspection.
- **Code Execution, Attachments & Sessions:** Run fenced Python, C++, C, or Bash code blocks via `/run`, attach files with `/file` or `@path`, copy output with `/copy`, and save/reload sessions with `/save`, `/load`, and `/sessions`.

## Prerequisites

- **Python 3.11+** with `prompt_toolkit` and `rich`
- **`llama.cpp` (`llama-server`)** installed in `PATH` and local `.gguf` model weights
- **Alacritty** (if using `scripts/start-qwen.sh` to open server and chat windows)
- **Optional tools:** `wl-copy`, `xclip`, or `xsel` for `/copy`; `g++` or `gcc` for running C++/C code blocks via `/run`

## Setup

1. Create a virtual environment and install dependencies:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   pip install -e .
   ```

2. Copy .env.example to .env and update paths if needed:

   ```bash
    cp .env.example .env
   ```

## Running

### Option A: Launch Servers and Chat in Alacritty

```bash
./scripts/start-qwen.sh
```

### Option B: Run the Chat CLI Directly

```bash
PYTHONPATH=src python3 -m qwen_chat.chat
```

Or, after installing in editable mode (`pip install -e .`):

```bash
qwen-chat
```

## Key Controls and Commands

- Send prompt: Esc + Enter (Enter submits single-line slash commands and exit/quit)
- Switch model: Ctrl+G or /model [4b|7b]
- Redraw screen: Ctrl+L or /redraw
- System presets: /preset [default|cp|math|sys|concise] or /system [prompt]
- Session & code tools: `/save [name], /load <name>, /sessions, /run [n], /copy [code [n]], /file <path> [msg], /compact [n], /undo, /retry, /stats, /help`

## License

Licensed under the MIT License.
