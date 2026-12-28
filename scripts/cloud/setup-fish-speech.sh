#!/usr/bin/env bash
# Cloud GPU setup script for Fish Speech (Linux + NVIDIA CUDA VM)
set -euo pipefail

if ! command -v nvidia-smi >/dev/null 2>&1; then
  echo "ERROR: No NVIDIA CUDA GPU detected. Recommended: T4 16GB or L4 24GB."
  exit 1
fi

# System libraries Fish Speech needs to build pyaudio and load audio
if command -v apt-get >/dev/null 2>&1; then
  SUDO=""
  [ "$(id -u)" -eq 0 ] || SUDO="sudo"
  ${SUDO} apt-get update
  ${SUDO} apt-get install -y portaudio19-dev libsox-dev ffmpeg
else
  echo "WARNING: apt-get not found. Install portaudio, libsox and ffmpeg yourself before continuing."
fi

[ -d "fish-speech" ] || git clone --depth 1 https://github.com/fishaudio/fish-speech.git
cd fish-speech
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e .
echo "Setup complete. Follow fishaudio/fish-speech README to download checkpoints and launch inference."
