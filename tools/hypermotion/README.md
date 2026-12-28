# Hypermotion (`psiddharthdesign/hypermotion`)

- **Official Repo:** https://github.com/psiddharthdesign/hypermotion (Apache 2.0)
- **Project Identification:** Open-source native macOS/Windows motion design & animation tool (auto-layout, semantic keyframes, 3D camera, MP4/WebM/GIF export).
  - *Note:* Distinguished from `vivoCameraResearch/Hyper-Motion`, which is a separate PyTorch diffusion research framework for pose-guided human image animation.
- **Local Repo Path:** `tools/hypermotion/repo/` (gitignored)
- **Desktop App Install:** Download the latest `*-arm64.dmg` from https://github.com/psiddharthdesign/hypermotion/releases, drag `hyper-motion.app` into `/Applications`, and if unsigned run:
  ```bash
  xattr -cr /Applications/hyper-motion.app
  codesign --force --deep --sign - /Applications/hyper-motion.app
  ```
- **Or build from source (requires Node 20+ and pnpm 9+):**
  ```bash
  cd tools/hypermotion/repo
  pnpm install
  pnpm build:dir
  open release/mac-arm64/hyper-motion.app
  ```
