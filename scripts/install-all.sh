#!/usr/bin/env bash
# ==============================================================================
# install-all.sh — Sequential, fault-tolerant installer for AI Media Toolkit
# ==============================================================================
# - Installs tools sequentially into this repository (generation branch).
# - Checks dependencies and detects existing installations.
# - Logs stdout/stderr to logs/install-YYYYMMDD-HHMMSS.log.
# - Continues installing independent tools if one step fails; exits 1 if any did.
# - Python packages come from scripts/locks/ and cloned repos are checked out at
#   fixed commits. Homebrew packages are not pinned. Existing installs are kept.
# - NEVER downloads AI model checkpoints (see README "Model Download Instructions").
# ==============================================================================
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
LOG_DIR="${ROOT_DIR}/logs"
mkdir -p "${LOG_DIR}"
LOG_FILE="${LOG_DIR}/install-$(date '+%Y%m%d-%H%M%S').log"

RESULTS=()
FAILURES=0
record() {
  local status="$1" tool="$2" note="$3"
  if [ "${status}" = "FAILED" ]; then FAILURES=$((FAILURES+1)); fi
  RESULTS+=("$(printf "%-8s | %-15s | %s" "${status}" "${tool}" "${note}")")
  echo "[${status}] ${tool}: ${note}" | tee -a "${LOG_FILE}"
}

run_step() {
  local tool="$1"
  shift
  echo "" | tee -a "${LOG_FILE}"
  echo ">>> [${tool}] Starting..." | tee -a "${LOG_FILE}"
  if "$@" >>"${LOG_FILE}" 2>&1; then
    return 0
  else
    record "FAILED" "${tool}" "See ${LOG_FILE} for details"
    return 1
  fi
}

echo "============================================================" | tee -a "${LOG_FILE}"
echo " AI Media Toolkit — Full Installer" | tee -a "${LOG_FILE}"
echo " Root: ${ROOT_DIR}" | tee -a "${LOG_FILE}"
echo " Log : ${LOG_FILE}" | tee -a "${LOG_FILE}"
echo "============================================================" | tee -a "${LOG_FILE}"

# 0. Pre-flight check: macOS, Apple Silicon, disk space
ARCH="$(uname -m)"
FREE_GB="$(df -g / | awk 'NR==2{print $4}')"
echo "Detected arch=${ARCH}, free_disk=${FREE_GB} GiB" | tee -a "${LOG_FILE}"
if [ "${FREE_GB}" -lt 20 ]; then
  echo "WARNING: Less than 20 GiB free disk space (${FREE_GB} GiB). Large installs may fail." | tee -a "${LOG_FILE}"
fi

# 1. Directory scaffold
mkdir -p \
  "${ROOT_DIR}/tools"/{wan-2.2,hyperframes,hypermotion,manim,blender-mcp,threejs,comfyui,ffmpeg,moviepy,losslesscut,whisperx,fish-speech,chatterbox,audiocraft} \
  "${ROOT_DIR}/models"/{image,video,audio,speech} \
  "${ROOT_DIR}/projects" \
  "${ROOT_DIR}/outputs"/{videos,images,audio,subtitles} \
  "${ROOT_DIR}/environments" \
  "${ROOT_DIR}/scripts" \
  "${ROOT_DIR}/logs"

# 2. Homebrew core dependencies
if ! command -v brew >/dev/null 2>&1; then
  record "FAILED" "homebrew" "Homebrew not found. Install from https://brew.sh first."
else
  for pkg in uv ffmpeg pkg-config cairo pango cmake pnpm; do
    if brew list "${pkg}" >/dev/null 2>&1; then
      record "SKIP" "brew:${pkg}" "Already installed"
    else
      run_step "brew:${pkg}" brew install "${pkg}" && record "OK" "brew:${pkg}" "Installed"
    fi
  done

  # GUI desktop apps (Blender, LosslessCut)
  if [ -d "/Applications/Blender.app" ]; then
    record "SKIP" "blender" "Already installed in /Applications"
  else
    run_step "blender" brew install --cask blender && record "OK" "blender" "Installed via Homebrew Cask"
  fi

  if [ -d "/Applications/LosslessCut.app" ]; then
    record "SKIP" "losslesscut" "Already installed in /Applications"
  else
    run_step "losslesscut" brew install --cask losslesscut && record "OK" "losslesscut" "Installed via Homebrew Cask"
  fi
fi

# Helper: clone repo at a fixed commit if missing
clone_if_missing() {
  local tool="$1" url="$2" commit="$3"
  local dest="${ROOT_DIR}/tools/${tool}/repo"
  if [ -d "${dest}/.git" ] && git -C "${dest}" rev-parse -q --verify HEAD >/dev/null; then
    echo "${tool}: repo already cloned at ${dest}" >>"${LOG_FILE}"
    return 0
  fi
  if [ -e "${dest}" ]; then
    echo "${tool}: ${dest} exists but is not a complete clone; move it aside and re-run"
    return 1
  fi
  # Build in a side folder so an interrupted clone is never mistaken for a finished one
  local partial="${dest}.partial"
  rm -rf "${partial}"
  git init -q "${partial}" &&
    git -C "${partial}" remote add origin "${url}" &&
    git -C "${partial}" fetch --depth 1 origin "${commit}" &&
    git -C "${partial}" checkout -q --detach FETCH_HEAD &&
    mv "${partial}" "${dest}"
}

# Helper: install an environment's locked package versions
install_locked() {
  local name="$1"
  uv pip install --python "${ROOT_DIR}/environments/${name}/bin/python" -r "${SCRIPT_DIR}/locks/${name}.txt"
}

# Helper: ensure uv venv exists
ensure_venv() {
  local name="$1" pyver="$2"
  local env_dir="${ROOT_DIR}/environments/${name}"
  if [ -x "${env_dir}/bin/python" ]; then
    echo "venv ${name} already exists" >>"${LOG_FILE}"
    return 0
  fi
  uv venv --python "${pyver}" "${env_dir}"
}

# 3. Install Python interpreters via uv
if command -v uv >/dev/null 2>&1; then
  run_step "uv-python" uv python install 3.11 3.12 && record "OK" "uv-python" "Python 3.11 & 3.12 ready"
fi

# 4. Wan 2.2 (Cloud GPU prepared — do NOT download 5B/14B checkpoints locally)
if run_step "wan-2.2" clone_if_missing "wan-2.2" "https://github.com/Wan-Video/Wan2.2.git" "1ea34ff48f87168174e12956e200b1d908b1c5ff"; then
  record "CLOUD" "wan-2.2" "Repo cloned; checkpoints skipped (use tools/wan-2.2/wan2_2_colab.ipynb)"
fi

# 5. HyperFrames (HTML-based video creation)
if run_step "hyperframes-repo" clone_if_missing "hyperframes" "https://github.com/heygen-com/hyperframes.git" "b5d1569e2dbf72382b40d146f2bea2321f92dad0"; then
  if [ ! -f "${ROOT_DIR}/tools/hyperframes/package.json" ]; then
    record "FAILED" "hyperframes" "tools/hyperframes/package.json is missing"
  elif [ -x "${ROOT_DIR}/tools/hyperframes/node_modules/.bin/hyperframes" ]; then
    record "SKIP" "hyperframes" "Already installed"
  else
    run_step "hyperframes" bash -c "cd '${ROOT_DIR}/tools/hyperframes' && npm ci" && record "OK" "hyperframes" "Repo + CLI installed"
  fi
fi

# 6. Hypermotion (psiddharthdesign/hypermotion native motion design tool)
if run_step "hypermotion" clone_if_missing "hypermotion" "https://github.com/psiddharthdesign/hypermotion.git" "538b1d066b56d491a7431c9dfded7d8e90862dc0"; then
  if [ -d "/Applications/hyper-motion.app" ]; then
    record "OK" "hypermotion" "Repo cloned & /Applications/hyper-motion.app installed"
  else
    record "PARTIAL" "hypermotion" "Repo cloned; see tools/hypermotion/README.md for desktop app DMG"
  fi
fi

# 7. Manim (isolated venv)
if run_step "manim-venv" ensure_venv "manim" "3.12"; then
  if "${ROOT_DIR}/environments/manim/bin/manim" --version >/dev/null 2>&1; then
    record "SKIP" "manim" "Already installed"
  else
    run_step "manim" install_locked "manim" && record "OK" "manim" "Installed in environments/manim"
  fi
fi

# 8. Blender MCP (ahujasid/mcp-for-blender)
if run_step "blender-mcp-repo" clone_if_missing "blender-mcp" "https://github.com/ahujasid/mcp-for-blender.git" "ed60f22a78d1a30e57178622092dcb6bda0fa9e6"; then
  if run_step "blender-mcp-venv" ensure_venv "blender-mcp" "3.12"; then
    if [ -x "${ROOT_DIR}/environments/blender-mcp/bin/mcp-for-blender" ]; then
      record "SKIP" "blender-mcp" "Already installed"
    else
      run_step "blender-mcp" install_locked "blender-mcp" && record "OK" "blender-mcp" "Repo + mcp-for-blender installed"
    fi
  fi
fi

# 9. Three.js (npm project)
if [ ! -f "${ROOT_DIR}/tools/threejs/package.json" ]; then
  record "FAILED" "threejs" "tools/threejs/package.json is missing"
elif [ -d "${ROOT_DIR}/tools/threejs/node_modules/three" ]; then
  record "SKIP" "threejs" "Already installed"
else
  run_step "threejs" bash -c "cd '${ROOT_DIR}/tools/threejs' && npm ci" && record "OK" "threejs" "Installed in tools/threejs"
fi

# 10. ComfyUI (isolated venv with PyTorch MPS — NO large models downloaded)
if run_step "comfyui-repo" clone_if_missing "comfyui" "https://github.com/comfyanonymous/ComfyUI.git" "b893c8950700d42762c6ce08dbd7acf659a384be"; then
  if run_step "comfyui-venv" ensure_venv "comfyui" "3.12"; then
    if "${ROOT_DIR}/environments/comfyui/bin/python" -c "import torch, aiohttp" >/dev/null 2>&1; then
      record "SKIP" "comfyui" "Already installed"
    else
      run_step "comfyui" install_locked "comfyui" && record "OK" "comfyui" "Installed (MPS-ready, no models downloaded)"
    fi
  fi
fi

# 11. MoviePy (isolated venv)
if run_step "moviepy-venv" ensure_venv "moviepy" "3.12"; then
  if "${ROOT_DIR}/environments/moviepy/bin/python" -c "import moviepy" >/dev/null 2>&1; then
    record "SKIP" "moviepy" "Already installed"
  else
    run_step "moviepy" install_locked "moviepy" && record "OK" "moviepy" "Installed in environments/moviepy"
  fi
fi

# 12. WhisperX (Python 3.11 isolated venv — runs CPU int8 on Apple Silicon)
if run_step "whisperx-venv" ensure_venv "whisperx" "3.11"; then
  if "${ROOT_DIR}/environments/whisperx/bin/whisperx" --help >/dev/null 2>&1; then
    record "SKIP" "whisperx" "Already installed"
  else
    run_step "whisperx" install_locked "whisperx" && record "OK" "whisperx" "Installed in environments/whisperx (CPU/int8 on M4)"
  fi
fi

# 13. Fish Speech (Cloud GPU prepared)
if run_step "fish-speech" clone_if_missing "fish-speech" "https://github.com/fishaudio/fish-speech.git" "0f8a12e8a651062fdee9c33a894bdccd3a8513f1"; then
  record "CLOUD" "fish-speech" "Repo cloned; checkpoints skipped (use tools/fish-speech/fish_speech_colab.ipynb)"
fi

# 14. Chatterbox (Cloud GPU prepared; upstream archived MIT)
if run_step "chatterbox" clone_if_missing "chatterbox" "https://github.com/resemble-ai/chatterbox.git" "cc812d31d4a9b05452a1b906b086f5417a4cbd4a"; then
  record "CLOUD" "chatterbox" "Repo cloned; checkpoints skipped (use tools/chatterbox/chatterbox_colab.ipynb)"
fi

# 15. AudioCraft / MusicGen (Python 3.11 isolated venv)
if run_step "audiocraft-repo" clone_if_missing "audiocraft" "https://github.com/facebookresearch/audiocraft.git" "896ec7c47f5e5d1e5aa1e4b260c4405328bf009d"; then
  if run_step "audiocraft-venv" ensure_venv "audiocraft" "3.11"; then
    if "${ROOT_DIR}/environments/audiocraft/bin/python" -c "import transformers, torch, soundfile" >/dev/null 2>&1; then
      record "SKIP" "audiocraft" "Already installed"
    else
      run_step "audiocraft" install_locked "audiocraft" && record "OK" "audiocraft" "Repo cloned + lightweight Transformers MusicGen installed"
    fi
  fi
fi

echo "" | tee -a "${LOG_FILE}"
echo "============================================================" | tee -a "${LOG_FILE}"
echo " Installation Summary" | tee -a "${LOG_FILE}"
echo "============================================================" | tee -a "${LOG_FILE}"
for line in "${RESULTS[@]}"; do
  echo "  ${line}" | tee -a "${LOG_FILE}"
done
echo "" | tee -a "${LOG_FILE}"

echo "No models were downloaded. See README.md 'Model Download Instructions'." | tee -a "${LOG_FILE}"
echo "Run '${ROOT_DIR}/scripts/check-installations.sh' to verify everything." | tee -a "${LOG_FILE}"

if [ "${FAILURES}" -gt 0 ]; then
  echo "${FAILURES} step(s) FAILED. See ${LOG_FILE}" | tee -a "${LOG_FILE}"
  exit 1
fi
