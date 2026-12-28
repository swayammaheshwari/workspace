#!/usr/bin/env bash
# ==============================================================================
# check-gpu.sh — Inspect Apple Silicon GPU, Metal/MPS, Memory & Disk Space
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

echo "============================================================"
echo " AI Media Toolkit — Hardware, GPU & Storage Check"
echo "============================================================"
echo "Root directory : ${ROOT_DIR}"
echo "Timestamp      : $(date '+%Y-%m-%d %H:%M:%S %Z')"
echo ""

echo "--- macOS & CPU ---"
sw_vers
echo "Architecture   : $(uname -m)"
echo "Chip           : $(sysctl -n machdep.cpu.brand_string 2>/dev/null || echo 'Unknown')"
echo "CPU Cores      : $(sysctl -n hw.ncpu 2>/dev/null || echo 'Unknown') (Perf: $(sysctl -n hw.perflevel0.logicalcpu 2>/dev/null || echo '?'), Eff: $(sysctl -n hw.perflevel1.logicalcpu 2>/dev/null || echo '?'))"
MEM_BYTES="$(sysctl -n hw.memsize 2>/dev/null || echo 0)"
MEM_GB=$(( MEM_BYTES / 1024 / 1024 / 1024 ))
echo "Unified Memory : ${MEM_GB} GB (${MEM_BYTES} bytes)"
echo ""

echo "--- GPU / Metal ---"
if command -v system_profiler >/dev/null 2>&1; then
  system_profiler SPDisplaysDataType 2>/dev/null | grep -E "Chipset Model|Total Number of Cores|Metal Support|Vendor|Resolution" | sed 's/^[[:space:]]*/  /' || true
fi
echo ""

echo "--- Storage ---"
df -h / | awk 'NR==1 || NR==2 {print "  " $0}'
if [ -d "${ROOT_DIR}" ]; then
  echo "  Toolkit size : $(du -sh "${ROOT_DIR}" 2>/dev/null | awk '{print $1}')"
fi
echo ""

echo "--- PyTorch MPS Availability (per installed venv) ---"
FOUND_VENV=0
for env_dir in "${ROOT_DIR}"/environments/*; do
  [ -d "${env_dir}" ] || continue
  py="${env_dir}/bin/python"
  [ -x "${py}" ] || continue
  name="$(basename "${env_dir}")"
  if "${py}" -c "import torch" >/dev/null 2>&1; then
    FOUND_VENV=1
    "${py}" - "${name}" <<'PY'
import sys, torch
name = sys.argv[1]
mps_built = getattr(torch.backends, "mps", None) is not None and torch.backends.mps.is_built()
mps_avail = getattr(torch.backends, "mps", None) is not None and torch.backends.mps.is_available()
cuda_avail = torch.cuda.is_available()
print(f"  [{name}] torch={torch.__version__} | mps_built={mps_built} | mps_available={mps_avail} | cuda={cuda_avail}")
PY
  fi
done
if [ "${FOUND_VENV}" -eq 0 ]; then
  echo "  No virtual environments with PyTorch found yet."
fi

echo ""
echo "--- Hardware Guidance (16 GB Unified Memory) ---"
echo "  - CUDA is NOT available on macOS; use Metal/MPS (PyTorch) or Apple MLX."
echo "  - Comfortable locally : SD 1.5, Whisper Small/Medium (CPU int8), MusicGen Small, Manim, MoviePy, FFmpeg, Three.js, HyperFrames."
echo "  - Heavy / Cloud GPU   : Wan 2.2 (5B/14B), Fish Speech, Chatterbox (large runs), SDXL/Flux video workflows."
echo "  - Safe model budget   : Keep individual local model caches under ~4-6 GB to leave headroom for macOS + unified RAM."
