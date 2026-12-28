#!/usr/bin/env bash
# ==============================================================================
# cleanup.sh — Safe interactive cleanup of caches, logs, and temp artifacts
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

echo "============================================================"
echo " AI Media Toolkit — Safe Cleanup Utility"
echo "============================================================"
echo "Current usage:"
du -sh "${ROOT_DIR}/logs" "${ROOT_DIR}/outputs" "${ROOT_DIR}/models" "${ROOT_DIR}/environments" "${ROOT_DIR}/tools" 2>/dev/null || true
echo ""

confirm() {
  local prompt="$1"
  read -r -p "${prompt} [y/N]: " reply
  [[ "${reply}" =~ ^[Yy]$ ]]
}

if confirm "1) Delete log files in logs/ older than 14 days?"; then
  find "${ROOT_DIR}/logs" -type f -name "*.log" -mtime +14 -print -delete || true
fi

if confirm "2) Clear Python __pycache__ directories inside this toolkit?"; then
  find "${ROOT_DIR}" -type d -name "__pycache__" -prune -exec rm -rf {} + 2>/dev/null || true
  echo "  Cleared __pycache__ directories."
fi

if confirm "3) Clear ComfyUI temp files (tools/comfyui/repo/temp)?"; then
  if [ -d "${ROOT_DIR}/tools/comfyui/repo/temp" ]; then
    rm -rf "${ROOT_DIR}/tools/comfyui/repo/temp/"*
    echo "  Cleared ComfyUI temp directory."
  else
    echo "  Nothing to clear."
  fi
fi

echo ""
echo "Note: steps 4 and 5 affect the whole Mac, not only this toolkit."

if command -v uv >/dev/null 2>&1 && confirm "4) Remove unused entries from the uv cache shared by all your projects (uv cache prune)?"; then
  uv cache prune || true
fi

if command -v brew >/dev/null 2>&1 && confirm "5) Remove old versions and downloads for ALL Homebrew packages (brew cleanup -s)?"; then
  brew cleanup -s || true
fi

if [ -d "${ROOT_DIR}/tools/build" ] || [ -d "${ROOT_DIR}/tools/downloads" ]; then
  echo ""
  echo "Note: Legacy local FFmpeg build files exist in tools/build and tools/downloads."
  if confirm "6) Remove tools/build and tools/downloads (keeps installed FFmpeg)?"; then
    rm -rf "${ROOT_DIR}/tools/build" "${ROOT_DIR}/tools/downloads"
    echo "  Removed tools/build and tools/downloads."
  fi
fi

echo ""
echo "Cleanup complete. Remaining free disk space: $(df -h / | awk 'NR==2{print $4}')"
