# AI Media Toolkit (`generation` branch)

Complete AI video production and media development environment set up on the `generation` branch of this repository, tuned for Apple Silicon with 16 GB unified memory.

## Detected Hardware & Environment

| Property | Detected Value |
| --- | --- |
| Chip | **Apple M4** (`arm64`, 10-core CPU: 4P + 6E, 10-core GPU, **Metal 4**) |
| Unified Memory | **16 GB** |
| Storage | **228 GiB** SSD (~256 GB class; **132 GiB free** after setup) |
| OS | **macOS 27.2.1** (Build `26B131`) |
| Core Runtimes | Homebrew `7.0.22`, Node `v22.24.0`, npm `10.9.9`, pnpm `12.31.0`, `uv 0.14.0`, Python `3.11.18` & `3.12.16` (via `uv`), FFmpeg `9.1`, CMake `4.5.2`, `pkg-config 3.0.11`, Cairo `1.18.6`, Pango `1.59.0` |
| CUDA | Not available on macOS — PyTorch **MPS** (`mps_available=True`) verified in `comfyui`, `whisperx`, and `audiocraft` |

> **Git Hygiene:** All cloned upstream repos (`tools/*/repo/`), isolated Python virtual environments (`environments/*`), model weights (`models/*/*`), `node_modules/`, outputs, and logs are gitignored so the `generation` branch stays lightweight. Only this README, the workspace page (`index.html`), directory markers, starter files, per-tool READMEs, management scripts, version locks, and cloud GPU notebooks are tracked.

Open [index.html](index.html) in a browser for a one-page overview of the workspace.

---

## Directory Structure

```text
./
├── tools/
│   ├── wan-2.2/         # Cloud Colab notebook + cloned repo
│   ├── hyperframes/     # hyperframes@0.10.79 CLI + cloned repo
│   ├── hypermotion/     # psiddharthdesign/hypermotion cloned repo + DMG instructions
│   ├── manim/           # Uses environments/manim
│   ├── blender-mcp/     # ahujasid/mcp-for-blender repo + environments/blender-mcp
│   ├── threejs/         # three@0.175.0 + starter index.html scene
│   ├── comfyui/         # ComfyUI repo + environments/comfyui (MPS-ready)
│   ├── ffmpeg/          # Pre-existing local build preserved; Homebrew FFmpeg 9.1 on PATH
│   ├── moviepy/         # Uses environments/moviepy
│   ├── losslesscut/     # /Applications/LosslessCut.app v3.70.2
│   ├── whisperx/        # Uses environments/whisperx (CPU/int8 on M4)
│   ├── fish-speech/     # Cloud Colab notebook + cloned repo
│   ├── chatterbox/      # Cloud Colab notebook + cloned repo
│   └── audiocraft/      # Official repo + Transformers MusicGen starter script
├── models/
│   ├── image/
│   ├── video/
│   ├── audio/
│   └── speech/
├── projects/
├── outputs/
│   ├── videos/
│   ├── images/
│   ├── audio/
│   └── subtitles/
├── environments/        # 6 isolated uv virtual environments
├── scripts/             # All scripts
│   ├── install-all.sh
│   ├── check-installations.sh
│   ├── check-gpu.sh
│   ├── cleanup.sh
│   ├── dashboard.py     # Serves the workspace page: add scripts, push
│   ├── cloud/           # Cloud GPU VM setup scripts
│   ├── media/           # Media generation scripts
│   ├── custom/          # Scripts you add from the page
│   └── locks/           # Exact Python package versions per environment
├── logs/
├── index.html           # One-page overview of the workspace
└── README.md
```

---

## Status of All 14 Tools

| # | Tool | Status | Version / Details | Environment / Location |
| --- | --- | --- | --- | --- |
| 1 | **Wan 2.2** | Cloud Prepared | Repo cloned (`Wan-Video/Wan2.2`) + Colab/CUDA scripts. Checkpoints skipped (5B/14B exceed 16 GB RAM). | `tools/wan-2.2/` |
| 2 | **HyperFrames** | Installed | `hyperframes@0.10.79` CLI + cloned repo (`heygen-com/hyperframes`) | `tools/hyperframes/` |
| 3 | **Hypermotion** | Repo Cloned (Manual DMG) | `psiddharthdesign/hypermotion` (native macOS motion design app). Desktop `.app` not auto-installed because releases are unsigned / require ad-hoc signing. | `tools/hypermotion/` |
| 4 | **Manim** | Installed | `Manim Community v0.22.1` (MacTeX skipped — optional) | `environments/manim/` |
| 5 | **Blender MCP** | Installed | `Blender 5.3.1` + `mcp-for-blender` (`ahujasid/mcp-for-blender`) | `/Applications/Blender.app` + `environments/blender-mcp/` |
| 6 | **Three.js** | Installed | `three@0.175.0` + rotating torus-knot starter scene | `tools/threejs/` |
| 7 | **ComfyUI** | Installed (No Models) | Official repo + PyTorch `2.16.0` (MPS enabled) | `tools/comfyui/repo/` + `environments/comfyui/` |
| 8 | **FFmpeg** | Installed | Homebrew `ffmpeg 9.1` (pre-existing local build in `tools/ffmpeg/` preserved) | `/opt/homebrew/bin/ffmpeg` |
| 9 | **MoviePy** | Installed | `moviepy 2.2.1` | `environments/moviepy/` |
| 10 | **LosslessCut** | Installed | `LosslessCut v3.70.2` via Homebrew Cask | `/Applications/LosslessCut.app` |
| 11 | **WhisperX** | Installed (No Models) | `whisperx` + PyTorch `2.8.0` (use `--device cpu --compute_type int8` on M4) | `environments/whisperx/` |
| 12 | **Fish Speech** | Cloud Prepared | Repo cloned (`fishaudio/fish-speech`) + Colab/CUDA scripts. Checkpoints skipped. | `tools/fish-speech/` |
| 13 | **Chatterbox** | Cloud Prepared | Repo cloned (`resemble-ai/chatterbox`, MIT, archived upstream) + Colab/CUDA scripts. Checkpoints skipped. | `tools/chatterbox/` |
| 14 | **AudioCraft / MusicGen** | Installed (Lightweight) | Official repo cloned + Hugging Face Transformers `5.27.1` / PyTorch `2.16.0` MusicGen starter (avoids macOS `xformers`/`av` build failures). | `tools/audiocraft/` + `environments/audiocraft/` |

---

## How to Activate Environments & Launch Each Tool

### Add Scripts and Push from the Workspace Page
```bash
python3 scripts/dashboard.py       # then open http://127.0.0.1:8765
```
- **Add a script** saves it to `scripts/custom/` (`.sh`, `.py`, `.js` or `.mjs`). The page does not run it.
- **Push to GitHub** lists every change in the repository, not only scripts, then commits and pushes the current branch to `origin`. It refuses files that look like secrets or are over 50 MB; this is a basic check, so read the list before you push.
- The server listens on this Mac only. Stop it with Ctrl+C.

### Management Scripts
```bash
./scripts/check-installations.sh   # Verify all 14 tools and core dependencies
./scripts/check-gpu.sh             # Inspect Apple M4 GPU, Metal 4, MPS, RAM, and disk
./scripts/install-all.sh           # Sequential, fault-tolerant install/repair script
./scripts/cleanup.sh               # Interactive cleanup of caches, logs, and build files
```

- `check-installations.sh` and `install-all.sh` exit with status 1 when something is missing or a step fails.
- `install-all.sh` installs the Python versions listed in `scripts/locks/` and checks out fixed commits of the cloned repos, so a fresh install matches this README. Homebrew packages and the cloud GPU scripts are not pinned. To upgrade a tool, upgrade it in its environment and refresh the lock file (the command is at the top of each file).
- Cleanup steps 4 (`uv` cache) and 5 (Homebrew) affect the whole Mac, not only this toolkit.

### Python Environments (`environments/`)
```bash
# Activate any isolated environment:
source environments/manim/bin/activate
source environments/moviepy/bin/activate
source environments/blender-mcp/bin/activate
source environments/comfyui/bin/activate
source environments/whisperx/bin/activate
source environments/audiocraft/bin/activate

# Exit a virtual environment:
deactivate
```

### Launch Commands per Tool
- **HyperFrames:**
  ```bash
  cd tools/hyperframes && ./node_modules/.bin/hyperframes preview starter
  ./node_modules/.bin/hyperframes render starter --output ../../outputs/videos/demo.mp4
  ```
  Both use the starter composition in `tools/hyperframes/starter/`. The first render downloads a headless Chrome build.
- **Hypermotion (desktop app, optional unsigned install):**
  See [tools/hypermotion/README.md](tools/hypermotion/README.md) — run `bash tools/hypermotion/repo/install.sh` (or download the latest `*-arm64.dmg` from GitHub Releases) to install `/Applications/hyper-motion.app`.
- **Manim:**
  ```bash
  source environments/manim/bin/activate
  manim --version
  manim -pql path/to/scene.py SceneName
  ```
- **Blender & Blender MCP:**
  ```bash
  open -a Blender
  # Or CLI:
  blender --version
  # Start MCP server (after installing addon.py inside Blender):
  environments/blender-mcp/bin/mcp-for-blender
  ```
  See [tools/blender-mcp/README.md](tools/blender-mcp/README.md) for addon + MCP client JSON setup.
- **Three.js:**
  ```bash
  cd tools/threejs && npm run dev
  ```
- **ComfyUI (Apple Silicon M4 / MPS):**
  ```bash
  source environments/comfyui/bin/activate
  python tools/comfyui/repo/main.py --force-fp16
  # Open http://127.0.0.1:8188
  ```
- **FFmpeg:**
  ```bash
  ffmpeg -version
  ```
- **MoviePy:**
  ```bash
  source environments/moviepy/bin/activate
  python -c "import moviepy; print(moviepy.__version__)"
  ```
- **LosslessCut:**
  ```bash
  open -a LosslessCut
  ```
- **WhisperX (CPU int8 on Apple Silicon):**
  ```bash
  source environments/whisperx/bin/activate
  whisperx input.mp3 --device cpu --compute_type int8 --model small --output_dir outputs/subtitles
  ```
- **AudioCraft / MusicGen (lightweight local starter):**
  ```bash
  source environments/audiocraft/bin/activate
  python scripts/media/generate_musicgen_local.py "chill lo-fi beat with soft piano" --device cpu --tokens 256
  ```

---

## Model Download Instructions (No Models Pre-Downloaded)

No large model weights were downloaded automatically (`models/` is currently `0 B`). Because this Mac has **16 GB unified memory** and a **256 GB-class SSD (132 GiB free)**, stick to compact models locally:

- **Image (ComfyUI — Stable Diffusion 1.5, ~4.27 GB):**
  Download it into `models/image/`, then link it into ComfyUI (run from the repository root):
  ```bash
  environments/comfyui/bin/hf download stable-diffusion-v1-5/stable-diffusion-v1-5 v1-5-pruned-emaonly.safetensors --local-dir models/image
  ln -s "$PWD/models/image/v1-5-pruned-emaonly.safetensors" tools/comfyui/repo/models/checkpoints/
  ```
- **Transcription (WhisperX — `small` ~460 MB or `medium` ~1.5 GB):**
  WhisperX automatically caches models on first run with `--model small` or `--model medium`.
- **Music (MusicGen Small, ~1.5 GB):**
  First run of `scripts/media/generate_musicgen_local.py` caches `facebook/musicgen-small` under `models/audio/`.
- **Optional LaTeX for Manim equations:**
  MacTeX (~4 GB) was skipped. Install later only if you need `MathTex` / `Tex`:
  - Lightweight: TinyTeX (https://yihui.org/tinytex/)
  - Full: `brew install --cask mactex-no-gui`

---

## Cloud GPU Setup (Google Colab / RunPod / Vast.ai)

Large models that exceed 16 GB unified memory are prepared for cloud CUDA GPUs:

| Tool | Recommended GPU | Notebook | Cloud VM Script |
| --- | --- | --- | --- |
| **Wan 2.2** (`TI2V-5B` / `14B`) | L4 (24 GB) or A100 (40/80 GB) | [tools/wan-2.2/wan2_2_colab.ipynb](tools/wan-2.2/wan2_2_colab.ipynb) | `scripts/cloud/setup-wan-2.2.sh` |
| **Fish Speech** | T4 (16 GB) or L4 (24 GB) | [tools/fish-speech/fish_speech_colab.ipynb](tools/fish-speech/fish_speech_colab.ipynb) | `scripts/cloud/setup-fish-speech.sh` |
| **Chatterbox** (archived MIT) | T4 (16 GB) or L4 (24 GB) | [tools/chatterbox/chatterbox_colab.ipynb](tools/chatterbox/chatterbox_colab.ipynb) | `scripts/cloud/setup-chatterbox.sh` |

Upload the `.ipynb` file to [Google Colab](https://colab.research.google.com/), select the recommended GPU runtime, and run cells sequentially.

---

## Disk Space Consumption Summary

| Location | Size |
| --- | --- |
| `environments/` (6 isolated Python venvs) | **3.9 GB** (`comfyui` 1.8 GB, `whisperx` 977 MB, `audiocraft` 793 MB, `manim` 230 MB, `moviepy` 88 MB, `blender-mcp` 28 MB) |
| `tools/` (cloned repos + npm + pre-existing `build/` & `ffmpeg/`) | **1.0 GB** (`hyperframes` 521 MB, pre-existing `build/` 281 MB, `ffmpeg/` 75 MB, `comfyui` 65 MB, `threejs` 31 MB, others ~90 MB) |
| `models/` | **0 B** |
| `/Applications/Blender.app` | **953 MB** |
| `/Applications/LosslessCut.app` | **401 MB** |
| Free Disk Space Remaining | **132 GiB** |

*(Optional: run `./scripts/cleanup.sh` if you want to remove the pre-existing `tools/build/` (281 MB) and `tools/downloads/` (12 MB) from the old local FFmpeg compile.)*

---

## Troubleshooting

1. **PyTorch MPS shows `False` in restricted shells:** Run `./scripts/check-gpu.sh` directly in macOS Terminal. Verified real state on this Mac is `mps_built=True | mps_available=True`.
2. **WhisperX errors with `float16` or CUDA:** Always pass `--device cpu --compute_type int8` on Apple Silicon (CTranslate2 does not support MPS natively).
3. **WhisperX speaker diarization (`--diarize`):** Requires accepting Hugging Face license terms for `pyannote` models and passing `--hf_token YOUR_TOKEN`.
4. **ComfyUI out-of-memory on 16 GB RAM:** Launch with `--force-fp16` (or `--lowvram`) and stick to SD 1.5 resolution (512×512 / 768×768).
5. **Hypermotion shows "damaged" on macOS:** Upstream releases are unsigned; clear quarantine and ad-hoc sign as documented in `tools/hypermotion/README.md`.
6. **Official `facebookresearch/audiocraft` install failures:** `xformers` and pinned `av` wheels frequently fail on macOS arm64; use `environments/audiocraft/` with Hugging Face Transformers MusicGen instead (`scripts/media/generate_musicgen_local.py`).
7. **Manim `MathTex` fails without LaTeX:** Install TinyTeX or `brew install --cask mactex-no-gui`, or use `Text()` instead of `MathTex()`.
