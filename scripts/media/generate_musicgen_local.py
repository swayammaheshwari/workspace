"""Lightweight local MusicGen starter script (Apple Silicon friendly).

Uses Hugging Face Transformers MusicGen (`facebook/musicgen-small`, ~1.5 GB)
to avoid xformers/av build failures from upstream AudioCraft on macOS arm64.

WARNING: First run downloads `facebook/musicgen-small` (~1.5 GB) into
         ../../models/audio/musicgen-small (or HF cache). Run explicitly when ready.
"""
from pathlib import Path
import argparse
import scipy.io.wavfile
import torch
from transformers import AutoProcessor, MusicgenForConditionalGeneration


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate short music clip with MusicGen-Small")
    parser.add_argument("prompt", help="Text prompt describing the music")
    parser.add_argument("--model", default="facebook/musicgen-small", help="Hugging Face model ID")
    parser.add_argument("--tokens", type=int, default=256, help="Max new tokens (~256 = ~5s)")
    parser.add_argument("--device", default="cpu", choices=["cpu", "mps"], help="Inference device")
    parser.add_argument("--out", default="", help="Output WAV path")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[2]
    out_path = Path(args.out) if args.out else root / "outputs" / "audio" / "musicgen_sample.wav"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cache_dir = root / "models" / "audio"
    cache_dir.mkdir(parents=True, exist_ok=True)

    print(f"Loading {args.model} on {args.device} (cache: {cache_dir})...")
    processor = AutoProcessor.from_pretrained(args.model, cache_dir=str(cache_dir))
    model = MusicgenForConditionalGeneration.from_pretrained(args.model, cache_dir=str(cache_dir)).to(args.device)

    inputs = processor(text=[args.prompt], padding=True, return_tensors="pt").to(args.device)
    print(f"Generating audio ({args.tokens} tokens)...")
    audio_values = model.generate(**inputs, max_new_tokens=args.tokens)
    sampling_rate = model.config.audio_encoder.sampling_rate
    scipy.io.wavfile.write(str(out_path), rate=sampling_rate, data=audio_values[0, 0].cpu().numpy())
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
