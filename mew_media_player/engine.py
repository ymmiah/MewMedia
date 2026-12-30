"""Playback engine abstraction.

The window talks to this interface only. The working backend today
is Qt Multimedia (FFmpeg backend). A libmpv backend can slot in
later behind the same interface without UI changes.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer


class PlaybackEngine(QObject):
    state_changed = Signal(str)        # playing | paused | stopped
    position_changed = Signal(int)     # ms
    duration_changed = Signal(int)     # ms
    media_ended = Signal()
    error = Signal(str)

    def set_video_output(self, widget):
        raise NotImplementedError
    def load(self, source: str):
        raise NotImplementedError
    def play(self):
        raise NotImplementedError
    def pause(self):
        raise NotImplementedError
    def stop(self):
        raise NotImplementedError
    def seek(self, position_ms: int):
        raise NotImplementedError
    def set_volume(self, percent: int):
        raise NotImplementedError
    def set_speed(self, rate: float):
        raise NotImplementedError
    def audio_tracks(self):
        raise NotImplementedError
    def subtitle_tracks(self):
        raise NotImplementedError
    def set_audio_track(self, index: int):
        raise NotImplementedError
    def set_subtitle_track(self, index: int):
        raise NotImplementedError

    @property
    def position(self):
        raise NotImplementedError
    @property
    def duration(self):
        raise NotImplementedError
    @property
    def state(self):
        raise NotImplementedError
    @property
    def volume(self):
        raise NotImplementedError
    @property
    def speed(self):
        raise NotImplementedError


class QtEngine(PlaybackEngine):
    """Qt Multimedia backend. Format support is whatever the
    bundled FFmpeg backend proves in tests; nothing more is claimed."""

    name = "Qt Multimedia (FFmpeg backend)"

    def __init__(self, parent=None):
        super().__init__(parent)
        self._player = QMediaPlayer(self)
        self._audio = QAudioOutput(self)
        self._player.setAudioOutput(self._audio)
        self._player.playbackStateChanged.connect(self._on_state)
        self._player.positionChanged.connect(lambda v: self.position_changed.emit(int(v)))
        self._player.durationChanged.connect(lambda v: self.duration_changed.emit(int(v)))
        self._player.mediaStatusChanged.connect(self._on_status)
        self._player.errorOccurred.connect(
            lambda _e, msg: self.error.emit(msg))

    def _on_state(self, state) -> None:
        mapping = {
            QMediaPlayer.PlaybackState.PlayingState: "playing",
            QMediaPlayer.PlaybackState.PausedState: "paused",
            QMediaPlayer.PlaybackState.StoppedState: "stopped",
        }
        self.state_changed.emit(mapping.get(state, "stopped"))

    def _on_status(self, status) -> None:
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.media_ended.emit()

    def set_video_output(self, output) -> None:
        # Accepts a QVideoWidget or a QVideoSink.
        if hasattr(output, "videoFrameChanged"):
            self._player.setVideoSink(output)
        else:
            self._player.setVideoOutput(output)

    def load(self, source: str) -> None:
        if "://" in source:
            self._player.setSource(QUrl(source))
        else:
            self._player.setSource(QUrl.fromLocalFile(source))

    def play(self) -> None:
        self._player.play()

    def pause(self) -> None:
        self._player.pause()

    def stop(self) -> None:
        self._player.stop()

    def seek(self, position_ms: int) -> None:
        self._player.setPosition(max(0, int(position_ms)))

    def set_volume(self, percent: int) -> None:
        self._audio.setVolume(max(0, min(100, percent)) / 100.0)

    def set_speed(self, rate: float) -> None:
        self._player.setPlaybackRate(float(rate))

    def _track_names(self, tracks) -> list[str]:
        names = []
        for i, track in enumerate(tracks):
            label = ""
            try:
                from PySide6.QtMultimedia import QMediaMetaData
                label = str(track.value(QMediaMetaData.Key.Title) or "")
                lang = track.value(QMediaMetaData.Key.Language)
                if lang is not None:
                    code = getattr(lang, "name", str(lang)).split(".")[-1]
                    if code and code != "AnyLanguage":
                        label = f"{label} ({code})".strip()
            except Exception:
                label = ""
            names.append(label or f"Track {i + 1}")
        return names

    def audio_tracks(self) -> list[str]:
        return self._track_names(self._player.audioTracks())

    def subtitle_tracks(self) -> list[str]:
        return self._track_names(self._player.subtitleTracks())

    def set_audio_track(self, index: int) -> None:
        self._player.setActiveAudioTrack(index)

    def set_subtitle_track(self, index: int) -> None:
        self._player.setActiveSubtitleTrack(index)

    @property
    def position(self) -> int:
        return self._player.position()

    @property
    def duration(self) -> int:
        return self._player.duration()

    @property
    def state(self) -> str:
        return {
            QMediaPlayer.PlaybackState.PlayingState: "playing",
            QMediaPlayer.PlaybackState.PausedState: "paused",
        }.get(self._player.playbackState(), "stopped")

    @property
    def volume(self) -> int:
        return round(self._audio.volume() * 100)

    @property
    def speed(self) -> float:
        return self._player.playbackRate()
