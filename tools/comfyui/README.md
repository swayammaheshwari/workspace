# ComfyUI (`comfyanonymous/ComfyUI`)

- **Official Repo:** https://github.com/comfyanonymous/ComfyUI
- **Local Repo Path:** `tools/comfyui/repo/` (gitignored)
- **Python Environment:** `environments/comfyui/` (PyTorch with Apple Silicon MPS)
- **Launch Command (Apple Silicon M4, 16 GB RAM):**
  ```bash
  source environments/comfyui/bin/activate
  python tools/comfyui/repo/main.py --force-fp16
  ```
  Then open http://127.0.0.1:8188 in your browser.
- **Recommended Lightweight Local Models (16 GB Unified Memory):**
  - **Stable Diffusion 1.5** (`v1-5-pruned-emaonly.safetensors`, ~4.27 GB) — place in `models/image/` (or symlink into `tools/comfyui/repo/models/checkpoints/`).
  - Avoid downloading SDXL/Flux/Wan video checkpoints locally unless using cloud GPUs.
- **No model checkpoints were downloaded automatically.**
