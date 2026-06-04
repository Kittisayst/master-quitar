# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this project does

Desktop app (PyQt6) that accepts a YouTube URL, downloads the audio with yt-dlp, and detects guitar chords using librosa's chroma features. Results are shown in a table (time → chord name).

## Setup

```
pip install -r requirements.txt
python main.py
```

FFmpeg is resolved automatically at runtime (`core/ffmpeg_setup.py`): system PATH is checked first, then `bin/ffmpeg.exe` in the project root, and finally downloaded via `imageio-ffmpeg` and saved to `bin/`. The `bin/` folder is git-ignored.

## Running

```
python main.py
```

## Architecture

```
main.py               # Entry point — creates QApplication and MainWindow
gui/
  main_window.py      # All UI logic; spawns _DetectionThread (QThread) for background work
core/
  downloader.py       # download_audio(url) → WAV path via yt-dlp + FFmpeg
  analyzer.py         # detect_chords(path) → [(seconds, chord_name), ...]
                      # format_time(seconds) → "M:SS" string
```

### Chord detection algorithm (`core/analyzer.py`)

1. Load audio as mono with `librosa.load`.
2. Extract chroma CQT features (`hop_length` = `sr * hop_seconds`, default 0.5 s).
3. For each frame, normalize the 12-bin chroma vector and take the dot-product against all 24 pre-built chord templates (12 major + 12 minor), picking the best match.
4. Emit only chord-*change* events (consecutive identical chords are collapsed).

Templates are built at module import time in `_CHORD_TEMPLATES`. Major = root + 4 + 7 semitones; minor = root + 3 + 7 semitones.

### Threading model

`_DetectionThread(QThread)` in `gui/main_window.py` does all blocking work (download + analysis) off the GUI thread. It emits three signals:
- `progress(str)` — status text updates
- `finished(list)` — chord list on success
- `error(str)` — exception message on failure

## Key tuning parameters

| Parameter | Location | Effect |
|---|---|---|
| `hop_seconds` | `analyzer.detect_chords` | Time resolution of chord frames; lower = finer but slower |
| Silence threshold `0.05` | `analyzer.detect_chords` | Frames below this chroma energy are skipped |
