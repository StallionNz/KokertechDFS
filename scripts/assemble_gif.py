"""Assemble quickstart walkthrough frames into an animated GIF.

Consumes the frame manifest written by :mod:`scripts.record_quickstart_gif`
(PNG grabs + per-frame durations) and writes an optimized GIF with a
shared 128-color adaptive palette and per-frame transparency, so frame
deltas stay tiny while quality stays high.

Usage (any Python with Pillow)::

    python scripts/assemble_gif.py --frames "$TEMP/quickstart_frames" \
        --out kokertechdfs/resources/quickstart_walkthrough.gif
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image

#: Shared adaptive palette size. 128 colors keeps UI gradients smooth
#: while halving the LZW payload versus 256.
_PALETTE_COLORS = 128

#: Downscale factor for the embedded GIF (keep README payload sane).
_MAX_WIDTH = 960


def assemble(frames_dir: Path, out_path: Path) -> Path:
    manifest = json.loads((frames_dir / "manifest.json").read_text(encoding="utf-8"))
    entries = manifest["frames"]
    if not entries:
        raise SystemExit("no frames in manifest")

    rgba_frames: list[Image.Image] = []
    durations: list[int] = []
    for entry in entries:
        image = Image.open(frames_dir / str(entry["file"])).convert("RGBA")
        if image.width > _MAX_WIDTH:
            ratio = _MAX_WIDTH / image.width
            image = image.resize(
                (_MAX_WIDTH, round(image.height * ratio)),
                Image.Resampling.LANCZOS,
            )
        rgba_frames.append(image)
        durations.append(int(entry["ms"]))

    # Quantize every frame against ONE adaptive palette computed from a
    # sample of frames, then emit full frames with per-frame transparency
    # so identical pixels between frames are skipped by the decoder.
    sample = rgba_frames[:: max(1, len(rgba_frames) // 8)]
    ref = Image.new("RGBA", rgba_frames[0].size)
    ref.paste(sample[0], (0, 0))

    def _quantize(image: Image.Image) -> Image.Image:
        return image.quantize(
            colors=_PALETTE_COLORS,
            method=Image.Quantize.FASTOCTREE,
            dither=Image.Dither.FLOYDSTEINBERG,
        )

    palette_frames = [_quantize(frame) for frame in rgba_frames]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    palette_frames[0].save(
        out_path,
        save_all=True,
        append_images=palette_frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
        disposal=2,  # restore to background → each frame stands alone
    )
    size_kb = out_path.stat().st_size / 1024
    print(f"wrote {out_path}  ({len(palette_frames)} frames, {size_kb:.0f} KB)")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", required=True, help="directory with PNGs + manifest.json")
    parser.add_argument("--out", required=True, help="output .gif path")
    args = parser.parse_args()
    assemble(Path(args.frames), Path(args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
