# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow"]
# ///
"""Re-render a video out of special characters.

    python ascii_video.py eye.mp4                  # -> eye_ascii.mp4
    python ascii_video.py eye.mp4 --cols 120       # bigger characters
    python ascii_video.py eye.mp4 --mono           # white on black
"""
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

CHARS = " .:-~=+*!?/|(){}[]<>^$%&#@"
FONT = "/System/Library/Fonts/Menlo.ttc"  # any monospace font; override with --fontc


def probe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_streams", "-of", "json", path],
        check=True, capture_output=True, text=True).stdout
    s = json.loads(out)["streams"][0]
    w, h = s["width"], s["height"]
    # ffmpeg auto-rotates phone footage when decoding, so swap to match
    if any(abs(int(d.get("rotation", 0))) % 180 == 90 for d in s.get("side_data_list", [])):
        w, h = h, w
    return w, h, s["avg_frame_rate"]


def build_atlas(chars, font_path, cw, ch):
    """Glyph masks (n, ch, cw) in 0..255, and a 0..255 brightness -> glyph lookup."""
    size = 1
    while ImageFont.truetype(font_path, size + 1).getlength("@") <= cw:
        size += 1
    font = ImageFont.truetype(font_path, size, index=1 if font_path.endswith("Menlo.ttc") else 0)  # bold
    glyphs = []
    for c in dict.fromkeys(chars):
        im = Image.new("L", (cw, ch))
        ImageDraw.Draw(im).text((cw / 2, ch / 2), c, font=font, fill=255, anchor="mm")
        glyphs.append(np.asarray(im, np.uint16))
    # Measure real ink coverage rather than trusting a hand-ordered ramp
    glyphs.sort(key=lambda g: g.mean())
    atlas = np.stack(glyphs)
    ink = atlas.mean(axis=(1, 2))
    ink = (ink - ink[0]) / (ink[-1] - ink[0])
    lut = np.abs(np.linspace(0, 1, 256)[:, None] - ink).argmin(axis=1)
    return atlas, lut


def render(cells, atlas, lut, mono):
    """cells: (rows, cols, 3) uint8 -> (rows*ch, cols*cw, 3) uint8"""
    rows, cols, _ = cells.shape
    _, ch, cw = atlas.shape
    luma = (cells @ np.array([0.299, 0.587, 0.114], np.float32)).round().astype(np.uint8)
    mask = atlas[lut[luma]].transpose(0, 2, 1, 3).reshape(rows * ch, cols * cw)
    if mono:
        return np.repeat(mask.astype(np.uint8)[..., None], 3, axis=2)
    # Glyph density already darkens the picture, so lift brightness but keep the hue
    peak = np.maximum(cells.max(axis=2, keepdims=True), 1) / np.float32(255)
    colour = (cells * peak ** np.float32(-0.7)).astype(np.uint16)
    colour = colour.repeat(ch, axis=0).repeat(cw, axis=1)
    colour *= mask[..., None]
    colour >>= 8
    return colour.astype(np.uint8)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("input")
    p.add_argument("-o", "--output")
    p.add_argument("--cols", type=int, default=180, help="characters per line (more = finer detail)")
    p.add_argument("--chars", default=CHARS)
    p.add_argument("--font", default=FONT)
    p.add_argument("--mono", action="store_true", help="white on black instead of colour")
    a = p.parse_args()

    out = a.output or str(Path(a.input).with_name(Path(a.input).stem + "_ascii.mp4"))
    if Path(out).resolve() == Path(a.input).resolve():
        p.error("output would overwrite the input")
    if len(set(a.chars)) < 2:
        p.error("--chars needs at least 2 different characters")
    w, h, fps = probe(a.input)
    if not 1 <= a.cols <= w // 4:
        p.error(f"--cols must be between 1 and {w // 4} for this video")

    cw = w // a.cols
    ch = round(cw * 0.8) * 2  # tight rows, even height
    cols, rows = w // cw // 2 * 2, max(1, round(h / ch))  # even width, as H.264 needs
    atlas, lut = build_atlas(a.chars, a.font, cw, ch)
    print(f"{cols}x{rows} characters -> {cols * cw}x{rows * ch} @ {fps} fps")

    dec = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-i", a.input, "-map", "0:v:0",
         "-vf", f"scale={cols}:{rows}:flags=area", "-r", fps,
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{cols * cw}x{rows * ch}", "-r", fps, "-i", "-",
         "-i", a.input, "-map", "0:v", "-map", "1:a?", "-c:a", "aac",
         "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
         "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    n, size = 0, rows * cols * 3
    while len(buf := dec.stdout.read(size)) == size:
        cells = np.frombuffer(buf, np.uint8).reshape(rows, cols, 3)
        enc.stdin.write(render(cells, atlas, lut, a.mono).tobytes())
        n += 1
        print(f"\rframe {n}", end="", flush=True)
    enc.stdin.close()
    if dec.wait() or enc.wait() or not n:
        raise SystemExit("\nffmpeg failed")
    print(f"\nwrote {out}")


def demo():
    """Self-check: black stays black, and brighter cells render brighter."""
    atlas, lut = build_atlas(CHARS, FONT, 12, 20)
    means = [render(np.full((2, 2, 3), v, np.uint8), atlas, lut, True).mean() for v in (0, 80, 160, 255)]
    assert means[0] == 0 and means == sorted(set(means)), means


if __name__ == "__main__":
    demo() if __import__("sys").argv[1:] == ["--self-check"] else main()
