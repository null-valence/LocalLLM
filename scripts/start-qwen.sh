#!/bin/bash

MODEL_DIR="/run/media/sujal/Windows/Users/HP/OneDrive/Apps/Local_LLMs"

# 1. Open Alacritty and start both 4B (port 8080) and 7B (port 8081) servers
alacritty -T "Llama Servers (4B:8080 | 7B:8081)" -e bash -c "
trap 'kill 0' SIGINT SIGTERM EXIT
llama-server -m \"$MODEL_DIR/qwen-4b.gguf\" --alias qwen-4b --port 8080 -ngl 99 -np 1 -c 8192 &
llama-server -m \"$MODEL_DIR/qwen-7b.gguf\" --alias qwen-7b --port 8081 -ngl 99 -np 1 -c 8192 &
wait
exec bash" &

# 2. Wait for the servers to initialize
sleep 5

# 3. Open another Alacritty window and start your python chat script
alacritty -T "Qwen Chat" -e bash -c "PYTHONPATH=\"$HOME/Projects/LocalLLM/src\" python3 -m qwen_chat.chat; exec bash"
