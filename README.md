# ascii_video

Turn any video into an ASCII-art video. Each frame is rebuilt out of characters
(` .:-~=+*!?/|(){}[]<>^$%&#@`), in colour or in white on black. The output keeps
the original resolution, frame rate and audio.

One Python file, no GPU needed.

## Requirements

- **Python 3.10+**
- **ffmpeg** and **ffprobe** on your `PATH`
- **numpy** and **pillow**

Install ffmpeg:

```bash
brew install ffmpeg          # macOS
sudo apt install ffmpeg      # Debian / Ubuntu
winget install ffmpeg        # Windows
```

Install the Python packages:

```bash
pip install numpy pillow
```

Or skip the install step and use [uv](https://docs.astral.sh/uv/), which reads the
dependencies listed at the top of the script:

```bash
uv run ascii_video.py input.mp4
```

## Quick start

```bash
python ascii_video.py my_video.mp4
```

This writes `my_video_ascii.mp4` in the same folder as the input. Progress is
printed frame by frame:

```
180x192 characters -> 2160x3840 @ 60/1 fps
frame 458
wrote my_video_ascii.mp4
```

Any format ffmpeg can read works as input (`.mp4`, `.mov`, `.mkv`, `.webm`, `.avi`, …).
Phone videos shot in portrait come out the right way up.

## Options

| Option | Default | What it does |
|---|---|---|
| `-o`, `--output FILE` | `<input>_ascii.mp4` | Where to write the result. |
| `--cols N` | `180` | Characters per line. More = finer detail and smaller characters; fewer = chunkier, more "ASCII" look. |
| `--mono` | off | White characters on black instead of the video's colours. |
| `--chars "STRING"` | `` .:-~=+*!?/\|(){}[]<>^$%&#@`` | The characters to draw with. Order doesn't matter: they are sorted by how much ink each one uses. Include a space so black areas stay black. |
| `--font PATH` | Menlo (macOS) | Path to a monospace `.ttf`/`.ttc` font. **Required on Linux and Windows** (see below). |

## Examples

```bash
# Chunkier characters, easier to read
python ascii_video.py clip.mp4 --cols 100

# Very fine detail
python ascii_video.py clip.mp4 --cols 300

# Classic terminal look
python ascii_video.py clip.mp4 --mono

# Custom output name
python ascii_video.py clip.mp4 -o out/clip_ascii.mp4

# Only block characters
python ascii_video.py clip.mp4 --chars " ░▒▓█"

# Only binary
python ascii_video.py clip.mp4 --chars " 01" --mono
```

## Fonts on Linux and Windows

The default font is macOS's Menlo. On other systems, pass any monospace font with
`--font`:

```bash
# Linux
python ascii_video.py clip.mp4 --font /usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf

# Windows
python ascii_video.py clip.mp4 --font C:\Windows\Fonts\consolab.ttf
```

If you use `--chars` with symbols such as `░▒▓█`, pick a font that has those glyphs.

## Tips

- **Choosing `--cols`:** start at 100–180 for phone screens and 200–300 for a
  4K video on a big screen. The maximum allowed is the video width ÷ 4.
- **Speed:** rendering scales with resolution. A 4K clip takes much longer than a
  1080p one. To get a quick preview, cut a short piece first:
  `ffmpeg -i clip.mp4 -t 5 -c copy short.mp4`
- **Dark videos:** colour mode lifts dark areas so they stay visible. In
  `--mono`, very dark scenes turn mostly into spaces.
- **Audio:** the original audio track is re-encoded to AAC and kept. Videos
  without audio work fine.

## How it works

1. `ffprobe` reads the video's size and frame rate.
2. Every character is drawn once into a small tile, and the characters are sorted
   by how much of the tile they fill (`.` is light, `@` is heavy).
3. `ffmpeg` shrinks each frame to one pixel per character cell.
4. Each cell's brightness picks a character, and its colour tints that character.
5. The tiles are put together into a full-size frame and piped back into `ffmpeg`,
   which encodes H.264 and adds the original audio.

Frames are streamed through pipes, so memory use stays low even for long videos.

## Self-check

```bash
python ascii_video.py --self-check
```

Exits silently if the renderer works (uses the default macOS font).
