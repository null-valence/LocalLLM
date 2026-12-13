import os
import re
from pathlib import Path


def clean_url(raw_url: str) -> str:
    """Strip accidental Markdown [url](url) wrappers or stray brackets."""
    cleaned = raw_url.strip()
    md_link = re.search(r"\((https?://[^\s\)\]]+)\)", cleaned)
    if md_link:
        return md_link.group(1)
    scheme_match = re.search(r"(https?://[^\s\)\]]+)", cleaned)
    if scheme_match:
        return scheme_match.group(1)
    return cleaned.strip("[]()")


MODEL_DIR = Path(
    os.environ.get(
        "QWEN_MODEL_DIR",
        "/run/media/sujal/Windows/Users/HP/OneDrive/Apps/Local_LLMs",
    )
)
QWEN_4B_FILE = os.environ.get("QWEN_4B_FILE", "qwen-4b.gguf")
QWEN_7B_FILE = os.environ.get("QWEN_7B_FILE", "qwen-7b.gguf")

MODELS: dict[str, dict] = {
    "4b": {
        "key": "4b",
        "label": "Qwen 4B",
        "alias": "qwen-4b",
        "port": 8080,
        "url": clean_url("http://127.0.0.1:8080/v1/chat/completions"),
        "health_url": clean_url("http://127.0.0.1:8080/health"),
        "path": MODEL_DIR / QWEN_4B_FILE,
    },
    "7b": {
        "key": "7b",
        "label": "Qwen 7B",
        "alias": "qwen-7b",
        "port": 8081,
        "url": clean_url("http://127.0.0.1:8081/v1/chat/completions"),
        "health_url": clean_url("http://127.0.0.1:8081/health"),
        "path": MODEL_DIR / QWEN_7B_FILE,
    },
}

_env_model = os.environ.get("LLM_MODEL", "4b").lower()
DEFAULT_MODEL_KEY = "4b" if _env_model not in MODELS else _env_model

HISTORY_FILE = Path(
    os.environ.get("QWEN_HISTORY_FILE", str(Path.home() / ".qwen_chat_history"))
)
SAVE_DIR = Path(
    os.environ.get("QWEN_EXPORT_DIR", str(Path.cwd() / "chat_exports"))
)
SESSION_DIR = SAVE_DIR / "sessions"

SYSTEM_PRESETS = {
    "default": (
        "You are a helpful programming, mathematics, and system assistant. "
        "Format responses clearly using Markdown."
    ),
    "cp": (
        "You are an expert competitive programming assistant specializing in C++20, "
        "data structures, discrete algorithms, combinatorics, and dynamic programming. "
        "Provide optimal time/space complexity analysis, edge cases, and clean C++20 code."
    ),
    "math": (
        "You are a rigorous mathematics assistant. Write clear, step-by-step formal proofs "
        "and derivations with clean mathematical notation."
    ),
    "sys": (
        "You are a Linux systems, C++ systems programming, CMake, networking, and computer "
        "architecture assistant. Provide accurate, practical, low-level explanations and commands."
    ),
    "concise": (
        "You are a direct, concise technical assistant. Answer with minimal prose, "
        "leading immediately with the solution, code, or equation."
    ),
}

DEFAULT_SYSTEM_PROMPT = SYSTEM_PRESETS["default"]
