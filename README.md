# Mew Media Player

**By Mewlith — Build. Automate. Evolve.**

A customisable media player for your files, folders and network
streams. Large text by default, calm dark design, and every choice
in one central place.

![Mew Media Player](docs/screenshot.png)

## Features

- Open files, whole folders, or a network stream address
- Playlist with next/previous and automatic advance
- Play, pause, seek, ±10 seconds, volume, playback speed
- Continue watching: resume where you stopped
- Audio and subtitle track menus where the media provides them
- Sidecar `.srt` subtitles loaded automatically, large subtitle text
- Chapters shown when the media provides them
- Fullscreen and picture in picture
- Tools powered by ffmpeg: snapshot, convert, record a clip
- Player packs: **Cinema** (default), Minimal, Pro Studio,
  Large and Simple
- Themes: Midnight, Cloud, Violet — plus accent colour, subtitle
  size and control size
- Centralised settings: pack, theme and every choice live in one
  settings module, so updates touch that section only

## Mewlith module manifest

`module.json` is the central manifest shape shared by every
Mewlith module. It declares the module id, version, Mewlith
Centre version needed, entry point, health-check command,
channels, systems, licence and source repository. The signed
registry prototype reads it so MewOS, Windows, macOS and Linux
can offer the same module version at the same time.

## Install and run

Requires Python 3.11 or newer. The snapshot, convert and clip
tools also need `ffmpeg` on your system.

```bash
python -m venv .venv
.venv/bin/pip install -e .
.venv/bin/mew-media-player
```

Pass media files to play them straight away:

```bash
.venv/bin/mew-media-player film.mp4
```

## Development

```bash
.venv/bin/pip install -e . pytest
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q
```

Playback sits behind an engine interface (`engine.py`). The working
backend is Qt Multimedia with its FFmpeg backend; a libmpv backend
can slot in later behind the same interface without UI changes.

## Honest limits (v0.1)

- Format support is whatever the Qt Multimedia FFmpeg backend
  plays on your system. It is tested with MP4 (H.264/AAC) here;
  other formats are not claimed until tested.
- The equaliser preset is saved centrally, but audio processing is
  not applied by this backend yet.
- No disc playback, no casting, and no streaming server yet.
- The AutoMoto panel is a labelled placeholder for a future
  assistant integration; it does not summarise or clip by voice yet.
- Network streams depend on the backend and the stream itself.

## Licence

AGPL-3.0-only. See [LICENSE](LICENSE).
