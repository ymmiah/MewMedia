"""Media tools backed by ffmpeg/ffprobe when available.

Every tool returns (ok, message). Nothing is faked: if ffmpeg is
missing or fails, the message says so plainly.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

MEDIA_EXTENSIONS = {
    ".mp4", ".mkv", ".avi", ".mov", ".webm", ".m4v", ".mpg", ".mpeg",
    ".mp3", ".flac", ".wav", ".ogg", ".m4a", ".aac", ".opus",
}


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


def _run(args: list[str]) -> tuple[bool, str]:
    if not ffmpeg_available():
        return False, "ffmpeg is not installed, so this tool cannot run."
    proc = subprocess.run(args, capture_output=True, text=True, timeout=600)
    if proc.returncode == 0:
        return True, "Done."
    tail = (proc.stderr or proc.stdout).strip().splitlines()
    return False, tail[-1] if tail else "ffmpeg failed."


def snapshot(source: str, position_ms: int, destination: str) -> tuple[bool, str]:
    seconds = max(0.0, position_ms / 1000.0)
    return _run(["ffmpeg", "-y", "-ss", f"{seconds:.3f}", "-i", source,
                 "-frames:v", "1", destination])


def convert(source: str, destination: str) -> tuple[bool, str]:
    return _run(["ffmpeg", "-y", "-i", source, destination])


def record_clip(source: str, start_ms: int, end_ms: int,
                destination: str) -> tuple[bool, str]:
    if end_ms <= start_ms:
        return False, "Clip end must be after clip start."
    return _run(["ffmpeg", "-y", "-ss", f"{start_ms / 1000:.3f}",
                 "-to", f"{end_ms / 1000:.3f}", "-i", source,
                 "-c", "copy", destination])


def probe(source: str) -> dict:
    """Chapters and stream info via ffprobe; {} when unavailable."""
    if shutil.which("ffprobe") is None or "://" in source:
        return {}
    proc = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json",
         "-show_chapters", "-show_streams", "-show_format", source],
        capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        return {}
    try:
        return json.loads(proc.stdout)
    except ValueError:
        return {}


def chapters(source: str) -> list[dict]:
    result = []
    for chapter in probe(source).get("chapters", []):
        title = (chapter.get("tags") or {}).get("title") or "Chapter"
        result.append({"title": title,
                       "start_ms": int(float(chapter.get("start_time", 0)) * 1000)})
    return result


def scan_folder(folder: str) -> list[str]:
    root = Path(folder)
    if not root.is_dir():
        return []
    return sorted(str(p) for p in root.rglob("*")
                  if p.is_file() and p.suffix.lower() in MEDIA_EXTENSIONS)


# --- Subtitle sidecar (.srt) support -------------------------------------
_CUE = re.compile(
    r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*"
    r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*\n(.*?)(?=\n\s*\n|\Z)", re.S)


def parse_srt(text: str) -> list[tuple[int, int, str]]:
    cues = []
    for match in _CUE.finditer(text.replace("\r\n", "\n")):
        g = match.groups()
        start = ((int(g[0]) * 60 + int(g[1])) * 60 + int(g[2])) * 1000 + int(g[3])
        end = ((int(g[4]) * 60 + int(g[5])) * 60 + int(g[6])) * 1000 + int(g[7])
        body = re.sub(r"<[^>]+>", "", g[8]).strip()
        cues.append((start, end, body))
    return cues


def find_sidecar_subtitle(media: str) -> str | None:
    path = Path(media)
    for candidate in (path.with_suffix(".srt"),
                      path.with_name(path.stem + ".en.srt")):
        if candidate.exists():
            return str(candidate)
    return None


def cue_at(cues: list[tuple[int, int, str]], position_ms: int) -> str:
    for start, end, body in cues:
        if start <= position_ms <= end:
            return body
    return ""
