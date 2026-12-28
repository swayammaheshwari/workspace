#!/usr/bin/env bash
# ==============================================================================
# check-installations.sh — Verify all 14 AI Video & Media Tools
# ==============================================================================
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

PASS=0
WARN=0
FAIL=0

ok()   { printf "  [OK]    %-16s %s\n" "$1" "$2"; PASS=$((PASS+1)); }
warn() { printf "  [CLOUD] %-16s %s\n" "$1" "$2"; WARN=$((WARN+1)); }
fail() { printf "  [MISS]  %-16s %s\n" "$1" "$2"; FAIL=$((FAIL+1)); }

echo "============================================================"
echo " AI Media Toolkit — Installation Verification"
echo "============================================================"
echo "Root: ${ROOT_DIR}"
echo "Date: $(date '+%Y-%m-%d %H:%M:%S %Z')"
echo ""

echo "--- Core System Tools ---"
for cmd in brew git node npm npx pnpm uv pkg-config cmake; do
  if command -v "${cmd}" >/dev/null 2>&1; then
    ver="$("${cmd}" --version 2>/dev/null | head -n 1 || echo 'installed')"
    ok "${cmd}" "${ver}"
  else
    fail "${cmd}" "not found in PATH"
  fi
done
echo ""

echo "--- All 14 Media & AI Tools ---"

# 1. Wan 2.2 (Cloud GPU prepared)
if [ -d "${ROOT_DIR}/tools/wan-2.2/repo" ] && [ -f "${ROOT_DIR}/tools/wan-2.2/wan2_2_colab.ipynb" ]; then
  warn "wan-2.2" "Repo cloned + Colab/cloud scripts ready (5B/14B too large for 16GB M4)"
elif [ -f "${ROOT_DIR}/tools/wan-2.2/wan2_2_colab.ipynb" ]; then
  warn "wan-2.2" "Colab/cloud scripts ready (run install-all.sh to clone repo)"
else
  fail "wan-2.2" "Not prepared"
fi

# 2. HyperFrames
if [ -x "${ROOT_DIR}/tools/hyperframes/node_modules/.bin/hyperframes" ]; then
  ok "hyperframes" "CLI installed"
else
  fail "hyperframes" "CLI missing (run scripts/install-all.sh)"
fi

# 3. Hypermotion
if [ -d "/Applications/hyper-motion.app" ]; then
  ok "hypermotion" "/Applications/hyper-motion.app installed"
elif [ -d "${ROOT_DIR}/tools/hypermotion/repo" ]; then
  warn "hypermotion" "Source repo cloned at tools/hypermotion/repo (desktop app not yet in /Applications)"
else
  fail "hypermotion" "Not installed"
fi

# 4. Manim
if [ -x "${ROOT_DIR}/environments/manim/bin/manim" ]; then
  ver="$("${ROOT_DIR}/environments/manim/bin/manim" --version 2>/dev/null | head -n 1 || echo 'ok')"
  ok "manim" "${ver}"
else
  fail "manim" "venv missing (environments/manim)"
fi

# 5. Blender MCP (+ Blender app)
BLENDER_STATUS="Blender app missing"
if [ -d "/Applications/Blender.app" ]; then
  bver="$(/Applications/Blender.app/Contents/MacOS/Blender --version 2>/dev/null | head -n 1 || echo 'Blender installed')"
  BLENDER_STATUS="${bver}"
fi
if [ ! -x "${ROOT_DIR}/environments/blender-mcp/bin/mcp-for-blender" ] || [ ! -d "${ROOT_DIR}/tools/blender-mcp/repo" ]; then
  fail "blender-mcp" "${BLENDER_STATUS} | repo or mcp-for-blender missing"
elif [ ! -d "/Applications/Blender.app" ]; then
  fail "blender-mcp" "${BLENDER_STATUS} (repo & venv ready)"
else
  ok "blender-mcp" "${BLENDER_STATUS} + repo & venv ready"
fi

# 6. Three.js
if [ -f "${ROOT_DIR}/tools/threejs/package.json" ] && [ -d "${ROOT_DIR}/tools/threejs/node_modules/three" ]; then
  tver="$(node -p "require('${ROOT_DIR}/tools/threejs/node_modules/three/package.json').version" 2>/dev/null || echo 'ok')"
  ok "threejs" "three@${tver} installed"
else
  fail "threejs" "tools/threejs/node_modules/three missing"
fi

# 7. ComfyUI
if [ -d "${ROOT_DIR}/tools/comfyui/repo" ] && [ -x "${ROOT_DIR}/environments/comfyui/bin/python" ]; then
  mps="$("${ROOT_DIR}/environments/comfyui/bin/python" -c "import torch; print(f'torch {torch.__version__}, mps={torch.backends.mps.is_available()}')" 2>/dev/null || echo 'torch error')"
  ok "comfyui" "repo + venv ready (${mps})"
else
  fail "comfyui" "repo or venv missing"
fi

# 8. FFmpeg
if command -v ffmpeg >/dev/null 2>&1; then
  fver="$(ffmpeg -version 2>/dev/null | head -n 1 || echo 'ok')"
  ok "ffmpeg" "${fver}"
elif [ -x "${ROOT_DIR}/tools/ffmpeg/bin/ffmpeg" ]; then
  ok "ffmpeg" "local build present at tools/ffmpeg/bin/ffmpeg"
else
  fail "ffmpeg" "not found"
fi

# 9. MoviePy
if [ -x "${ROOT_DIR}/environments/moviepy/bin/python" ]; then
  mver="$("${ROOT_DIR}/environments/moviepy/bin/python" -c "import moviepy; from importlib.metadata import version; print('moviepy ' + version('moviepy'))" 2>/dev/null || echo 'import failed')"
  if [[ "${mver}" == *"failed"* ]]; then
    fail "moviepy" "${mver}"
  else
    ok "moviepy" "${mver}"
  fi
else
  fail "moviepy" "venv missing"
fi

# 10. LosslessCut
if [ -d "/Applications/LosslessCut.app" ]; then
  lcver="$(defaults read /Applications/LosslessCut.app/Contents/Info.plist CFBundleShortVersionString 2>/dev/null || echo 'installed')"
  ok "losslesscut" "/Applications/LosslessCut.app (v${lcver})"
else
  fail "losslesscut" "/Applications/LosslessCut.app not found"
fi

# 11. WhisperX
if [ -x "${ROOT_DIR}/environments/whisperx/bin/whisperx" ]; then
  wver="$("${ROOT_DIR}/environments/whisperx/bin/python" -c "import whisperx, torch; print(f'whisperx ok (torch {torch.__version__}, cpu/int8)')" 2>/dev/null || echo 'import failed')"
  if [[ "${wver}" == *"failed"* ]]; then
    fail "whisperx" "${wver}"
  else
    ok "whisperx" "${wver}"
  fi
else
  fail "whisperx" "venv missing"
fi

# 12. Fish Speech (Cloud GPU prepared)
if [ -d "${ROOT_DIR}/tools/fish-speech/repo" ] && [ -f "${ROOT_DIR}/tools/fish-speech/fish_speech_colab.ipynb" ]; then
  warn "fish-speech" "Repo cloned + Colab/cloud scripts ready (large GPU model)"
elif [ -f "${ROOT_DIR}/tools/fish-speech/fish_speech_colab.ipynb" ]; then
  warn "fish-speech" "Colab/cloud scripts ready"
else
  fail "fish-speech" "Not prepared"
fi

# 13. Chatterbox (Cloud GPU prepared / archived repo)
if [ -d "${ROOT_DIR}/tools/chatterbox/repo" ] && [ -f "${ROOT_DIR}/tools/chatterbox/chatterbox_colab.ipynb" ]; then
  warn "chatterbox" "Repo cloned (archived MIT) + Colab/cloud scripts ready"
elif [ -f "${ROOT_DIR}/tools/chatterbox/chatterbox_colab.ipynb" ]; then
  warn "chatterbox" "Colab/cloud scripts ready"
else
  fail "chatterbox" "Not prepared"
fi

# 14. AudioCraft / MusicGen
if [ -x "${ROOT_DIR}/environments/audiocraft/bin/python" ]; then
  aver="$("${ROOT_DIR}/environments/audiocraft/bin/python" -c "
try:
    import audiocraft
    print('audiocraft ok')
except Exception:
    import transformers, torch
    print(f'transformers MusicGen ok (transformers {transformers.__version__}, torch {torch.__version__})')
" 2>/dev/null || echo 'import failed')"
  if [[ "${aver}" == *"failed"* ]]; then
    fail "audiocraft" "${aver}"
  else
    ok "audiocraft" "${aver}"
  fi
else
  fail "audiocraft" "venv missing"
fi

echo ""
echo "------------------------------------------------------------"
echo " Summary: ${PASS} OK | ${WARN} Cloud/Partial | ${FAIL} Missing"
echo " Disk   : Toolkit=$(du -sh "${ROOT_DIR}" 2>/dev/null | awk '{print $1}') | Free=$(df -h / | awk 'NR==2{print $4}')"
echo "------------------------------------------------------------"

# Non-zero exit when anything is missing, so callers can rely on it
[ "${FAIL}" -eq 0 ]
