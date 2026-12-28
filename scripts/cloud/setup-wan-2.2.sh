#!/usr/bin/env bash
# Cloud GPU setup script for Wan 2.2 (Linux + NVIDIA CUDA VM, e.g., RunPod / Vast.ai / Lambda)
set -euo pipefail

if ! command -v nvidia-smi >/dev/null 2>&1; then
  echo "ERROR: No NVIDIA CUDA GPU detected. Wan 2.2 5B/14B requires a CUDA GPU (24GB+ VRAM recommended)."
  exit 1
fi

nvidia-smi
[ -d "Wan2.2" ] || git clone --depth 1 https://github.com/Wan-Video/Wan2.2.git
cd Wan2.2

python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
pip install "huggingface_hub[cli]"

echo ""
echo "Setup complete! Download checkpoints manually when ready:"
echo "  huggingface-cli download Wan-AI/Wan2.2-TI2V-5B --local-dir ./Wan2.2-TI2V-5B"
echo "  # Or for 14B (A100 80GB+): Wan-AI/Wan2.2-T2V-A14B"
