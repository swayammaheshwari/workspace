#!/usr/bin/env bash
# Cloud GPU setup script for Chatterbox (Linux + NVIDIA CUDA VM)
set -euo pipefail

if ! command -v nvidia-smi >/dev/null 2>&1; then
  echo "ERROR: No NVIDIA CUDA GPU detected. Recommended: T4 16GB or L4 24GB."
  exit 1
fi

python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install chatterbox-tts torchaudio
echo "Setup complete. Note: Resemble AI archived upstream Chatterbox (MIT); model downloads still come from Hugging Face."
