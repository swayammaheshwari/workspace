# Wan 2.2 (Cloud GPU Prepared)

- **Official Repo:** https://github.com/Wan-Video/Wan2.2
- **Local Repo Path:** `tools/wan-2.2/repo/` (gitignored)
- **Why Cloud GPU:** Wan 2.2 offers 5B (`TI2V-5B`) and 14B MoE models requiring 24–80 GB VRAM (NVIDIA CUDA). A 16 GB unified-memory Apple M4 Mac cannot realistically run these checkpoints locally.
- **Files:**
  - `wan2_2_colab.ipynb` — Google Colab notebook (A100 / L4)
  - `scripts/cloud/setup-wan-2.2.sh` — Setup script for CUDA Linux VMs (RunPod, Vast.ai, Lambda)
- **No checkpoints were downloaded locally.**
