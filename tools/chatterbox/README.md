# Chatterbox (Cloud GPU Prepared)

- **Official Repo:** https://github.com/resemble-ai/chatterbox (MIT license; upstream product retired/archived by Resemble AI, codebase remains available)
- **Local Repo Path:** `tools/chatterbox/repo/` (gitignored)
- **Why Cloud GPU:** Expressive TTS/voice cloning models are best run on NVIDIA CUDA (T4 16 GB / L4 24 GB) on Google Colab or a cloud VM.
- **Files:**
  - `chatterbox_colab.ipynb` — Google Colab notebook
  - `scripts/cloud/setup-chatterbox.sh` — Setup script for CUDA Linux VMs
