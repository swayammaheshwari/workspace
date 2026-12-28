# Creater : Swayam Maheshwari

# workspace

Home of **Tiny cloud story**, a series of short, wordless 3D animations for Instagram: [@cloudberry_circus](https://www.instagram.com/cloudberry_circus).

Berry, a tiny cloud, fell out of the sky into an unknown circus. Each episode is about 25 seconds long, vertical (9:16), has no dialogue, and ends on a small cliffhanger. Berry shows her feelings as weather: rain when she is scared, a rainbow when she is happy, lightning hiccups when she is surprised.

Open `index.html` in a browser for a visual overview.

## Episodes

| Episode | Status (24 December 2026) |
|---|---|
| 1. The Giant Shadow | Posted 23 December 2026 |
| 2. The Elephant Was Scared Too | Scheduled for 24 December 2026, 7:00pm IST |
| 3. The Ringmaster's Whistle | Script drafted, character stills awaiting approval, not animated yet |

This repo holds the work for Episode 3. Episodes 1 and 2 were made elsewhere.

## Tools

| Tool | Version | Used for |
|---|---|---|
| [Blender](https://www.blender.org/) | 5.3.1 | Modelling, lighting and rendering the characters and circus, scripted in Python |
| [FFmpeg](https://ffmpeg.org/) | 9.1 | Joining frames, music and sound into the final MP4 |

The music and sound effects will be original and made in code.

Both tools live in `tools/`, which is not committed (about 1.6 GB). To set up another Mac with Apple silicon:

1. Download Blender 5.3.1 from [download.blender.org](https://download.blender.org/release/Blender5.3/) and copy `Blender.app` into `tools/`.
2. Download the [FFmpeg 9.1 source](https://ffmpeg.org/releases/ffmpeg-9.1.tar.xz), then build it with `--prefix` set to the full path of `tools/ffmpeg`, plus `--enable-videotoolbox --enable-audiotoolbox`.

## Files

```
index.html                 Project overview page
episode-3/characters.py    Builds the characters and circus, and renders the stills
episode-3/stills/          Rendered stills (1080 x 1920)
tools/                     Blender and FFmpeg (local only)
```

## Render the stills

From this folder:

```bash
tools/Blender.app/Contents/MacOS/Blender --background --factory-startup --python-exit-code 1 --python episode-3/characters.py
```

For a quick small draft of one shot, add `-- berry --scale 35`. The shots are `lineup`, `berry`, `elephant` and `mouse`.
