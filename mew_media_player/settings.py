"""Central settings for Mew Media Player.

One place owns every user choice: pack, theme, accent, subtitle
size, control size, resume, history. Future updates change this
section only; the rest of the player reads from here.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path


def default_config_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "mew-media-player" / "settings.json"


@dataclass
class Settings:
    pack: str = "cinema"            # cinema | minimal | pro | large
    theme: str = "midnight"         # midnight | cloud | violet
    accent: str = "#8b5cf6"
    subtitle_size: int = 28
    control_size: str = "large"     # small | large | extra-large
    resume: bool = True
    auto_subtitles: bool = True
    voice_control: bool = False
    hide_controls: bool = False
    volume: int = 72
    speed: float = 1.0
    eq_preset: str = "Cinema"
    # path -> {"position_ms": int, "duration_ms": int, "title": str}
    history: dict = field(default_factory=dict)
    path: str = field(default="", repr=False)

    @classmethod
    def load(cls, path: Path | None = None) -> "Settings":
        target = Path(path) if path else default_config_path()
        data: dict = {}
        if target.exists():
            try:
                data = json.loads(target.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                data = {}
        known = {f for f in cls.__dataclass_fields__ if f != "path"}
        settings = cls(**{k: v for k, v in data.items() if k in known})
        settings.path = str(target)
        return settings

    def save(self) -> None:
        target = Path(self.path) if self.path else default_config_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        data = asdict(self)
        data.pop("path", None)
        target.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def remember_position(self, media: str, position_ms: int,
                          duration_ms: int, title: str = "") -> None:
        if not media:
            return
        if duration_ms and position_ms >= duration_ms - min(5000, duration_ms // 10):
            self.history.pop(media, None)  # finished: start fresh next time
        else:
            self.history[media] = {
                "position_ms": int(position_ms),
                "duration_ms": int(duration_ms),
                "title": title or Path(media).stem,
            }
        self.save()

    def resume_position(self, media: str) -> int:
        if not self.resume:
            return 0
        entry = self.history.get(media) or {}
        return int(entry.get("position_ms", 0))

    def continue_watching(self) -> list[dict]:
        items = [{"path": p, **v} for p, v in self.history.items()]
        return sorted(items, key=lambda i: i["path"])
