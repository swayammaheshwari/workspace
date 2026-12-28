# Fish Speech (Cloud GPU Prepared)

- **Official Repo:** https://github.com/fishaudio/fish-speech
- **Local Repo Path:** `tools/fish-speech/repo/` (gitignored)
- **Why Cloud GPU:** Full TTS/voice cloning checkpoints and inference pipelines are GPU-intensive and best run on NVIDIA CUDA (T4 16 GB / L4 24 GB) rather than a 16 GB unified-memory M4 Mac.
- **Files:**
  - `fish_speech_colab.ipynb` — Google Colab notebook
  - `scripts/cloud/setup-fish-speech.sh` — Setup script for CUDA Linux VMs (RunPod, Vast.ai, Lambda)
