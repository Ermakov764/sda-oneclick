#!/usr/bin/env bash
set -euo pipefail
cd "$HOME/qwen4b-20261217"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
curl -fL --connect-timeout 15 --max-time 150 --retry 2 -o runtime.tar.gz.part https://github.com/ggml-org/llama.cpp/releases/download/b13417/llama-b13417-bin-ubuntu-x64.tar.gz
mv runtime.tar.gz.part runtime.tar.gz
sha256sum runtime.tar.gz > runtime.sha256
mkdir -p runtime
tar -xzf runtime.tar.gz -C runtime --strip-components=1
curl -fL --connect-timeout 15 --max-time 1200 --retry 2 -C - -o Qwen3-4B-Q4_K_M.gguf.part https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/bc640142c66e1fdd12af0bd68f40445458f3869b/Qwen3-4B-Q4_K_M.gguf
printf '%s\n' '7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5  Qwen3-4B-Q4_K_M.gguf.part' | sha256sum -c -
mv Qwen3-4B-Q4_K_M.gguf.part Qwen3-4B-Q4_K_M.gguf
runtime/llama-server --version > version.txt 2>&1
runtime/llama-server --help > help.txt 2>&1
date -u +%FT%TZ > SETUP_READY
