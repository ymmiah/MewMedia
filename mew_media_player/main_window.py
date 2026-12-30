"""Mew Media Player main window.

Design: Cinema pack by default, matching the approved MewOS
screen — slim library with thumbnail cards, dominant rounded
video with title/chips/subtitle overlays, one floating glass
control bar, rounded tracks/tools cards. Midnight Line style,
large text, everything customisable from central settings.
The window talks to the playback engine interface only.
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import (
    QAction, QColor, QImage, QKeySequence, QLinearGradient, QPainter,
    QPainterPath, QPixmap,
)
from PySide6.QtMultimedia import QVideoFrame, QVideoSink
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMainWindow, QMessageBox, QPushButton, QSlider, QVBoxLayout, QWidget,
)

from . import tools
from .engine import PlaybackEngine, QtEngine
from .packs import EQ_PRESETS, PACKS, THEMES, stylesheet
from .settings import Settings

SPEEDS = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0]


class VideoSurface(QWidget):
    """Paints decoded frames cover-cropped with rounded corners,
    so the picture fills the stage in every window mode."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.sink = QVideoSink(self)
        self._image = QImage()
        self.on_resize = None
        self.sink.videoFrameChanged.connect(self._on_frame)
        self.setMinimumSize(640, 360)
        self.setStyleSheet("VideoSurface { background: #070a14; border-radius: 26px; }")

    def _on_frame(self, frame: QVideoFrame) -> None:
        image = frame.toImage()
        if not image.isNull():
            self._image = image
            self.update()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.on_resize:
            self.on_resize()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(self.rect(), 26, 26)
        painter.setClipPath(path)
        painter.fillRect(self.rect(), QColor("#070a14"))
        if not self._image.isNull():
            scaled = self._image.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation)
            x = (self.width() - scaled.width()) // 2
            y = (self.height() - scaled.height()) // 2
            painter.drawImage(x, y, scaled)
        painter.end()


class EqBars(QWidget):
    """Equaliser bars visual; preset is saved centrally, audio
    processing arrives with the libmpv engine (labelled)."""

    HEIGHTS = [0.45, 0.72, 0.55, 0.92, 0.64, 0.82, 0.50]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(96)
        self.accent = QColor("#8b5cf6")

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        count = len(self.HEIGHTS)
        gap = 14
        bar_w = (self.width() - gap * (count - 1)) / count
        for i, frac in enumerate(self.HEIGHTS):
            h = self.height() * frac
            grad = QLinearGradient(0, self.height() - h, 0, self.height())
            grad.setColorAt(0, QColor("#c4b5fd"))
            grad.setColorAt(1, self.accent)
            painter.setBrush(grad)
            painter.drawRoundedRect(
                int(i * (bar_w + gap)), int(self.height() - h),
                int(bar_w), int(h), 8, 8)
        painter.end()


def format_time(ms: int) -> str:
    seconds = max(0, ms // 1000)
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def thumbnail_pixmap(source: str, width: int = 132, height: int = 78) -> QPixmap:
    """Real frame thumbnail via ffmpeg for local files; tasteful
    dark placeholder with a play glyph otherwise."""
    if source and "://" not in source and Path(source).exists():
        try:
            with tempfile.NamedTemporaryFile(suffix=".png",
                                             delete=False) as tmp:
                dest = tmp.name
            ok, _ = tools.snapshot(source, 2000, dest)
            if ok:
                pix = QPixmap(dest)
                Path(dest).unlink(missing_ok=True)
                if not pix.isNull():
                    return pix.scaled(
                        width, height,
                        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                        Qt.TransformationMode.SmoothTransformation).copy(
                            0, 0, width, height)
        except Exception:
            pass
    pix = QPixmap(width, height)
    painter = QPainter(pix)
    grad = QLinearGradient(0, 0, width, height)
    grad.setColorAt(0, QColor("#2a1b52"))
    grad.setColorAt(1, QColor("#121828"))
    painter.fillRect(pix.rect(), grad)
    painter.setPen(QColor("#c4b5fd"))
    font = painter.font()
    font.setPixelSize(30)
    painter.setFont(font)
    painter.drawText(pix.rect(), Qt.AlignmentFlag.AlignCenter, "▶")
    painter.end()
    return pix


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings | None = None,
                 engine: PlaybackEngine | None = None):
        super().__init__()
        self.settings = settings or Settings.load()
        self.engine = engine or QtEngine(self)
        self.playlist: list[str] = []
        self.current_index = -1
        self.current_source = ""
        self.cues: list[tuple[int, int, str]] = []
        self._seeking = False
        self._pip_window: QWidget | None = None

        self.setWindowTitle("Mew Media Player — plays everything")
        self.resize(1920, 1200)
        self._build_ui()
        self._build_menus()
        self._connect_engine()
        self.apply_pack(self.settings.pack, save=False)
        self.apply_theme(save=False)
        self.engine.set_volume(self.settings.volume)
        self.volume_slider.setValue(self.settings.volume)
        self.engine.set_speed(self.settings.speed)
        self._refresh_library()

    # -- UI construction --------------------------------------------------
    def _build_ui(self) -> None:
        root = QWidget()
        layout = QHBoxLayout(root)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(18)

        # Library (left, slim)
        self.library_panel = QFrame(objectName="panel")
        lib = QVBoxLayout(self.library_panel)
        lib.setContentsMargins(26, 26, 26, 26)
        lib.setSpacing(14)
        lib.addWidget(QLabel("Library", objectName="heading"))
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search videos, music, streams…")
        self.search_box.textChanged.connect(self._filter_library)
        lib.addWidget(self.search_box)
        lib.addWidget(QLabel("CONTINUE WATCHING", objectName="section"))
        self.library_list = QListWidget()
        self.library_list.setFixedHeight(296)
        self.library_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.library_list.itemClicked.connect(self._library_chosen)
        self.library_list.itemDoubleClicked.connect(self._library_chosen)
        lib.addWidget(self.library_list)
        lib.addWidget(QLabel("PLAYLIST", objectName="section"))
        self.playlist_list = QListWidget()
        self.playlist_list.setMaximumHeight(170)
        self.playlist_list.itemDoubleClicked.connect(
            lambda item: self.play_index(self.playlist_list.row(item)))
        lib.addWidget(self.playlist_list)
        lib.addWidget(QLabel("OPEN", objectName="section"))
        for label, slot in (("File or folder", self.open_files),
                            ("Network stream", self.open_stream)):
            btn = QPushButton(label, objectName="open-row")
            btn.clicked.connect(slot)
            lib.addWidget(btn)
        disc = QPushButton("Disc — coming soon", objectName="open-row")
        disc.setEnabled(False)
        disc.setToolTip("Disc playback arrives in a later Media update.")
        lib.addWidget(disc)
        open_btn = QPushButton("Open media", objectName="primary")
        open_btn.clicked.connect(self.open_files)
        lib.addWidget(open_btn)
        formats = QLabel(
            "Plays MKV, MP4, AVI, MOV, WebM, HEVC, AV1, FLAC, MP3 "
            "and more, where the engine supports them.",
            objectName="dim")
        formats.setWordWrap(True)
        lib.addWidget(formats)
        lib.addStretch(1)
        self.library_panel.setFixedWidth(352)
        layout.addWidget(self.library_panel)

        # Player stage (centre): video with overlays
        self.video = VideoSurface()
        self.video.on_resize = self._layout_overlays

        self.now_title = QLabel("Mew Media Player", objectName="title",
                                parent=self.video)
        self.now_detail = QLabel(
            "Open a file, folder or network stream to begin.",
            objectName="overlay-dim", parent=self.video)
        self.now_detail.setWordWrap(True)
        for _lbl in (self.now_title, self.now_detail):
            _lbl.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            _lbl.setStyleSheet("background: transparent;")

        self.chips = QWidget(self.video)
        self.chips.setStyleSheet("background: transparent;")
        chips_layout = QHBoxLayout(self.chips)
        chips_layout.setContentsMargins(0, 0, 0, 0)
        chips_layout.setSpacing(10)
        self.quality_chip = QPushButton("HD", objectName="chip")
        self.quality_chip.setEnabled(False)
        self.pip_chip = QPushButton("Picture in picture", objectName="chip")
        self.pip_chip.clicked.connect(self.toggle_pip)
        self.cast_chip = QPushButton("Cast", objectName="chip")
        self.cast_chip.setEnabled(False)
        self.cast_chip.setToolTip("Cast arrives in a later Media update.")
        for chip in (self.quality_chip, self.pip_chip, self.cast_chip):
            chip.setFixedHeight(44)
            chips_layout.addWidget(chip)

        self.big_play_btn = QPushButton("▶", objectName="bigplay",
                                        parent=self.video)
        self.big_play_btn.clicked.connect(self.toggle_play)
        self.big_play_btn.setVisible(False)

        self.subtitle_label = QLabel(
            "", alignment=Qt.AlignmentFlag.AlignCenter, parent=self.video)
        self.subtitle_label.setWordWrap(True)
        self.subtitle_label.setVisible(False)

        # Floating glass control bar (overlay)
        self.controls_bar = QFrame(objectName="glass", parent=self.video)
        controls_outer = QVBoxLayout(self.controls_bar)
        controls_outer.setContentsMargins(28, 16, 28, 18)
        controls_outer.setSpacing(8)
        self.seek_slider = QSlider(Qt.Orientation.Horizontal)
        self.seek_slider.sliderPressed.connect(
            lambda: setattr(self, "_seeking", True))
        self.seek_slider.sliderReleased.connect(self._seek_released)
        controls_outer.addWidget(self.seek_slider)
        self.chapter_label = QLabel("", objectName="dim")
        controls_outer.addWidget(self.chapter_label)
        controls = QHBoxLayout()
        controls.setSpacing(12)
        self.prev_btn = QPushButton("⏮", objectName="round")
        self.back_btn = QPushButton("−10s", objectName="round")
        self.play_btn = QPushButton("▶", objectName="play")
        self.fwd_btn = QPushButton("+10s", objectName="round")
        self.next_btn = QPushButton("⏭", objectName="round")
        self.prev_btn.clicked.connect(
            lambda: self.play_index(self.current_index - 1))
        self.next_btn.clicked.connect(
            lambda: self.play_index(self.current_index + 1))
        self.back_btn.clicked.connect(
            lambda: self.engine.seek(self.engine.position - 10000))
        self.fwd_btn.clicked.connect(
            lambda: self.engine.seek(self.engine.position + 10000))
        self.play_btn.clicked.connect(self.toggle_play)
        for btn in (self.prev_btn, self.back_btn, self.fwd_btn,
                    self.next_btn):
            btn.setFixedSize(60, 60)
        self.play_btn.setFixedSize(76, 76)
        for btn in (self.prev_btn, self.back_btn, self.play_btn,
                    self.fwd_btn, self.next_btn):
            controls.addWidget(btn)
        self.time_label = QLabel("0:00 / 0:00")
        controls.addWidget(self.time_label)
        controls.addStretch(1)
        self.speed_combo = QComboBox()
        self.speed_combo.addItems([f"Speed {s:g}×" for s in SPEEDS])
        self.speed_combo.setCurrentIndex(
            SPEEDS.index(self.settings.speed)
            if self.settings.speed in SPEEDS else 2)
        self.speed_combo.currentIndexChanged.connect(
            lambda i: self.set_speed(SPEEDS[i]))
        controls.addWidget(self.speed_combo)
        controls.addWidget(QLabel("Volume"))
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setFixedWidth(150)
        self.volume_slider.valueChanged.connect(self.set_volume)
        controls.addWidget(self.volume_slider)
        self.full_btn = QPushButton("⛶", objectName="round")
        self.full_btn.clicked.connect(self.toggle_fullscreen)
        controls.addWidget(self.full_btn)
        controls_outer.addLayout(controls)

        layout.addWidget(self.video, stretch=1)

        # Tracks, tools, AutoMoto (right, rounded cards)
        self.right_panel = QFrame(objectName="panel")
        right = QVBoxLayout(self.right_panel)
        right.setContentsMargins(26, 26, 26, 26)
        right.setSpacing(16)
        right.addWidget(QLabel("Tracks and tools", objectName="heading"))

        tracks_card = QFrame(objectName="card")
        tracks = QVBoxLayout(tracks_card)
        tracks.setContentsMargins(22, 20, 22, 20)
        tracks.setSpacing(10)
        tracks.addWidget(QLabel("Subtitles", objectName="card-heading"))
        self.subtitle_combo = QComboBox()
        self.subtitle_combo.currentIndexChanged.connect(
            self.engine.set_subtitle_track)
        tracks.addWidget(self.subtitle_combo)
        tracks.addWidget(QLabel("Audio track", objectName="dim"))
        self.audio_combo = QComboBox()
        self.audio_combo.currentIndexChanged.connect(
            self.engine.set_audio_track)
        tracks.addWidget(self.audio_combo)
        large_note = QLabel("Large subtitles follow your central size.",
                            objectName="dim")
        large_note.setWordWrap(True)
        tracks.addWidget(large_note)
        right.addWidget(tracks_card)

        eq_card = QFrame(objectName="card")
        eq_layout = QVBoxLayout(eq_card)
        eq_layout.setContentsMargins(22, 20, 22, 20)
        eq_layout.setSpacing(10)
        eq_layout.addWidget(QLabel("Equaliser", objectName="card-heading"))
        self.eq_bars = EqBars()
        eq_layout.addWidget(self.eq_bars)
        eq_row = QHBoxLayout()
        eq_row.addWidget(QLabel("Preset", objectName="dim"))
        self.eq_combo = QComboBox()
        self.eq_combo.addItems(EQ_PRESETS)
        self.eq_combo.setCurrentText(self.settings.eq_preset)
        self.eq_combo.setToolTip(
            "Preset is saved centrally. Audio processing arrives with "
            "the libmpv engine; it is not applied by this backend yet.")
        self.eq_combo.currentTextChanged.connect(self._eq_changed)
        eq_row.addWidget(self.eq_combo)
        eq_layout.addLayout(eq_row)
        right.addWidget(eq_card)

        self.tools_box = QWidget()
        self.tools_box.setStyleSheet("background: transparent;")
        tools_grid = QGridLayout(self.tools_box)
        tools_grid.setContentsMargins(0, 0, 0, 0)
        tools_grid.setSpacing(12)
        tool_defs = [("Convert", self.tool_convert),
                     ("Snapshot", self.tool_snapshot),
                     ("Record clip", self.tool_record_clip)]
        for i, (label, slot) in enumerate(tool_defs):
            btn = QPushButton(label)
            btn.clicked.connect(slot)
            tools_grid.addWidget(btn, i // 2, i % 2)
        stream_btn = QPushButton("Stream")
        stream_btn.setEnabled(False)
        stream_btn.setToolTip(
            "Streaming out arrives in a later Media update.")
        tools_grid.addWidget(stream_btn, 1, 1)
        right.addWidget(self.tools_box)

        right.addStretch(1)
        automoto = QFrame(objectName="automoto")
        auto_layout = QVBoxLayout(automoto)
        auto_layout.setContentsMargins(22, 20, 22, 20)
        auto_layout.setSpacing(10)
        auto_layout.addWidget(
            QLabel("AutoMoto", objectName="card-heading"))
        auto_note = QLabel(
            "Coming with MewOS. Summarise and clip by voice will live "
            "here; nothing is faked in this version.", objectName="dim")
        auto_note.setWordWrap(True)
        auto_layout.addWidget(auto_note)
        auto_btns = QHBoxLayout()
        for label in ("Summarise", "Make clip"):
            btn = QPushButton(label)
            btn.setEnabled(False)
            btn.setToolTip("Coming with MewOS.")
            auto_btns.addWidget(btn)
        auto_layout.addLayout(auto_btns)
        right.addWidget(automoto)
        self.right_panel.setFixedWidth(360)
        layout.addWidget(self.right_panel)

        self.setCentralWidget(root)
        self.engine.set_video_output(self.video.sink)
        QTimer.singleShot(0, self._layout_overlays)

    def _layout_overlays(self) -> None:
        """Position title, chips, big play, subtitle and the glass
        control bar over the video stage."""
        w, h = self.video.width(), self.video.height()
        if w <= 0 or h <= 0:
            return
        self.now_title.adjustSize()
        self.now_title.move(36, 28)
        self.now_detail.setFixedWidth(min(760, w - 72))
        self.now_detail.adjustSize()
        self.now_detail.move(38, 28 + self.now_title.height() + 6)
        self.chips.adjustSize()
        self.chips.move(max(36, w - self.chips.width() - 36), 36)
        self.big_play_btn.setFixedSize(124, 124)
        self.big_play_btn.move((w - 124) // 2, (h - 124) // 2 - 40)
        bar_h = 188
        self.controls_bar.setGeometry(32, h - bar_h - 28, w - 64, bar_h)
        self.subtitle_label.setFixedWidth(min(980, w - 160))
        self.subtitle_label.adjustSize()
        self.subtitle_label.move(
            (w - self.subtitle_label.width()) // 2,
            h - bar_h - 28 - self.subtitle_label.height() - 22)

    def _build_menus(self) -> None:
        media = self.menuBar().addMenu("Media")
        for label, slot, shortcut in (
                ("Open file…", self.open_files, "Ctrl+O"),
                ("Open folder…", self.open_folder, "Ctrl+Shift+O"),
                ("Open network stream…", self.open_stream, "Ctrl+N")):
            action = QAction(label, self, shortcut=QKeySequence(shortcut))
            action.triggered.connect(slot)
            media.addAction(action)

        playback = self.menuBar().addMenu("Playback")
        play_action = QAction("Play / pause", self,
                              shortcut=QKeySequence("Space"))
        play_action.triggered.connect(self.toggle_play)
        playback.addAction(play_action)
        speed_menu = playback.addMenu("Speed")
        for rate in SPEEDS:
            action = QAction(f"{rate:g}×", self)
            action.triggered.connect(
                lambda _c=False, r=rate: self.set_speed(r))
            speed_menu.addAction(action)
        pip_action = QAction("Picture in picture", self)
        pip_action.triggered.connect(self.toggle_pip)
        playback.addAction(pip_action)
        full_action = QAction("Fullscreen", self,
                              shortcut=QKeySequence("F"))
        full_action.triggered.connect(self.toggle_fullscreen)
        playback.addAction(full_action)

        tools_menu = self.menuBar().addMenu("Tools")
        for label, slot in (("Snapshot", self.tool_snapshot),
                            ("Convert…", self.tool_convert),
                            ("Record clip…", self.tool_record_clip)):
            action = QAction(label, self)
            action.triggered.connect(slot)
            tools_menu.addAction(action)

        view = self.menuBar().addMenu("View")
        pack_menu = view.addMenu("Player pack")
        for key, pack in PACKS.items():
            action = QAction(pack["name"], self)
            action.triggered.connect(
                lambda _c=False, k=key: self.apply_pack(k))
            pack_menu.addAction(action)
        theme_menu = view.addMenu("Theme")
        for key, theme in THEMES.items():
            action = QAction(theme["name"], self)
            action.triggered.connect(
                lambda _c=False, k=key: self.apply_theme(k))
            theme_menu.addAction(action)
        accent_menu = view.addMenu("Accent")
        for name, colour in (("Violet", "#8b5cf6"), ("Blue", "#3b82f6"),
                             ("Teal", "#14b8a6"), ("Amber", "#f59e0b"),
                             ("Pink", "#ec4899")):
            action = QAction(name, self)
            action.triggered.connect(
                lambda _c=False, c=colour: self.apply_theme(accent=c))
            accent_menu.addAction(action)
        size_menu = view.addMenu("Subtitle size")
        for size in (20, 28, 36, 44):
            action = QAction(f"{size} pt", self)
            action.triggered.connect(
                lambda _c=False, s=size: self.set_subtitle_size(s))
            size_menu.addAction(action)
        control_menu = view.addMenu("Control size")
        for size in ("small", "large", "extra-large"):
            action = QAction(size.replace("-", " ").title(), self)
            action.triggered.connect(
                lambda _c=False, s=size: self.apply_theme(control_size=s))
            control_menu.addAction(action)

    def _connect_engine(self) -> None:
        self.engine.state_changed.connect(self._on_state)
        self.engine.position_changed.connect(self._on_position)
        self.engine.duration_changed.connect(self._on_duration)
        self.engine.media_ended.connect(
            lambda: self.play_index(self.current_index + 1))
        self.engine.error.connect(
            lambda msg: self.now_detail.setText(f"Playback error: {msg}"))
        self._save_timer = QTimer(self)
        self._save_timer.setInterval(5000)
        self._save_timer.timeout.connect(self._save_position)
        self._save_timer.start()

    # -- Library and playlist ---------------------------------------------
    def _refresh_library(self) -> None:
        self.library_list.clear()
        for item in self.settings.continue_watching():
            left = max(0, item["duration_ms"] - item["position_ms"])
            entry = QListWidgetItem()
            entry.setData(Qt.ItemDataRole.UserRole, item["path"])
            entry.setData(Qt.ItemDataRole.UserRole + 1, item["title"])
            self.library_list.addItem(entry)
            card = QWidget()
            card.setStyleSheet("background: transparent;")
            row = QHBoxLayout(card)
            row.setContentsMargins(6, 6, 6, 6)
            row.setSpacing(14)
            thumb = QLabel(objectName="thumb")
            thumb.setPixmap(thumbnail_pixmap(item["path"]))
            thumb.setFixedSize(108, 64)
            thumb.setScaledContents(True)
            row.addWidget(thumb)
            texts = QVBoxLayout()
            texts.setSpacing(4)
            title = QLabel(item["title"])
            title.setStyleSheet(
                "font-size: 19px; font-weight: 750; background: transparent;")
            detail = QLabel(f"{format_time(left)} left", objectName="dim")
            texts.addWidget(title)
            texts.addWidget(detail)
            texts.addStretch(1)
            row.addLayout(texts)
            row.addStretch(1)
            from PySide6.QtCore import QSize
            entry.setSizeHint(QSize(276, 84))
            self.library_list.setItemWidget(entry, card)

    def _filter_library(self, text: str) -> None:
        needle = text.strip().lower()
        for i in range(self.library_list.count()):
            item = self.library_list.item(i)
            title = str(item.data(Qt.ItemDataRole.UserRole + 1) or "")
            item.setHidden(bool(needle) and needle not in title.lower())

    def _library_chosen(self, item) -> None:
        path = item.data(Qt.ItemDataRole.UserRole)
        if path:
            self.set_playlist([path], play=True)

    def set_playlist(self, sources: list[str], play: bool = False) -> None:
        self.playlist = list(sources)
        self.playlist_list.clear()
        for source in self.playlist:
            self.playlist_list.addItem(Path(source).name or source)
        if play and self.playlist:
            self.play_index(0)

    def play_index(self, index: int) -> None:
        if not (0 <= index < len(self.playlist)):
            return
        self._save_position()
        self.current_index = index
        self.current_source = self.playlist[index]
        self.playlist_list.setCurrentRow(index)
        self.now_title.setText(Path(self.current_source).stem
                               or self.current_source)
        self.now_detail.setText(self.current_source)
        self._load_subtitles()
        self._load_chapters()
        self.engine.load(self.current_source)
        resume_at = self.settings.resume_position(self.current_source)
        self.engine.play()
        if resume_at:
            QTimer.singleShot(300, lambda: self.engine.seek(resume_at))
        QTimer.singleShot(600, self._refresh_tracks)
        self._layout_overlays()

    def _refresh_tracks(self) -> None:
        for combo, names in ((self.audio_combo, self.engine.audio_tracks()),
                             (self.subtitle_combo,
                              self.engine.subtitle_tracks())):
            combo.blockSignals(True)
            combo.clear()
            combo.addItems(names or ["Default"])
            combo.blockSignals(False)

    def _load_subtitles(self) -> None:
        self.cues = []
        if not self.settings.auto_subtitles or "://" in self.current_source:
            return
        sidecar = tools.find_sidecar_subtitle(self.current_source)
        if sidecar:
            self.cues = tools.parse_srt(
                Path(sidecar).read_text(encoding="utf-8", errors="ignore"))

    def _load_chapters(self) -> None:
        chapters = tools.chapters(self.current_source)
        self.chapter_label.setText(
            "  •  ".join(c["title"] for c in chapters) if chapters else "")

    # -- Opening media ------------------------------------------------------
    def open_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "Open media", "",
            "Media files (*.mp4 *.mkv *.avi *.mov *.webm *.mp3 *.flac "
            "*.wav *.ogg *.m4a);;All files (*)")
        if files:
            self.set_playlist(files, play=True)

    def open_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Open folder")
        if folder:
            files = tools.scan_folder(folder)
            if files:
                self.set_playlist(files, play=True)
            else:
                QMessageBox.information(
                    self, "Open folder",
                    "No media files found in that folder.")

    def open_stream(self) -> None:
        url, ok = QInputDialog.getText(self, "Open network stream",
                                       "Stream address (https://…):")
        if ok and url.strip():
            self.set_playlist([url.strip()], play=True)

    # -- Playback controls --------------------------------------------------
    def toggle_play(self) -> None:
        if self.engine.state == "playing":
            self.engine.pause()
            self._save_position()
        elif self.current_source:
            self.engine.play()
        elif self.playlist:
            self.play_index(0)
        else:
            self.open_files()

    def set_volume(self, percent: int) -> None:
        self.engine.set_volume(percent)
        self.settings.volume = percent

    def set_speed(self, rate: float) -> None:
        self.engine.set_speed(rate)
        self.settings.speed = rate
        if rate in SPEEDS:
            self.speed_combo.blockSignals(True)
            self.speed_combo.setCurrentIndex(SPEEDS.index(rate))
            self.speed_combo.blockSignals(False)

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def toggle_pip(self) -> None:
        """Picture in picture: move the video stage into a small
        always-on-top window and back. Playback continues."""
        if self._pip_window is None:
            pip = QWidget(None, Qt.WindowType.WindowStaysOnTopHint
                          | Qt.WindowType.Tool)
            pip.setWindowTitle("Mew Media Player — picture in picture")
            layout = QVBoxLayout(pip)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.addWidget(self.video)
            close_btn = QPushButton("Back to main window")
            close_btn.clicked.connect(self.toggle_pip)
            layout.addWidget(close_btn)
            pip.resize(640, 400)
            pip.show()
            self._pip_window = pip
        else:
            centre = self.centralWidget().layout()
            centre.insertWidget(1, self.video, stretch=1)
            self._pip_window.close()
            self._pip_window = None
        QTimer.singleShot(0, self._layout_overlays)

    def _on_state(self, state: str) -> None:
        self.play_btn.setText("⏸" if state == "playing" else "▶")
        self.big_play_btn.setVisible(
            state != "playing" and bool(self.current_source))
        self._layout_overlays()

    def _on_position(self, position_ms: int) -> None:
        if not self._seeking:
            self.seek_slider.setValue(position_ms)
        self.time_label.setText(
            f"{format_time(position_ms)} / {format_time(self.engine.duration)}")
        if self.cues:
            text = tools.cue_at(self.cues, position_ms)
            self.subtitle_label.setText(text)
            self.subtitle_label.setVisible(bool(text))
            self._layout_overlays()

    def _on_duration(self, duration_ms: int) -> None:
        self.seek_slider.setRange(0, max(0, duration_ms))

    def _seek_released(self) -> None:
        self._seeking = False
        self.engine.seek(self.seek_slider.value())

    def _save_position(self) -> None:
        if self.current_source and self.engine.position:
            self.settings.remember_position(
                self.current_source, self.engine.position,
                self.engine.duration,
                Path(self.current_source).stem)
            self._refresh_library()

    # -- Tools ---------------------------------------------------------------
    def _tool_result(self, ok: bool, message: str) -> None:
        QMessageBox.information(
            self, "Mew Media Player",
            message if ok else f"Could not finish: {message}")

    def tool_snapshot(self) -> None:
        if not self.current_source:
            return
        dest, _ = QFileDialog.getSaveFileName(
            self, "Save snapshot", "snapshot.png", "PNG image (*.png)")
        if dest:
            self._tool_result(*tools.snapshot(
                self.current_source, self.engine.position, dest))

    def tool_convert(self) -> None:
        if not self.current_source:
            return
        dest, _ = QFileDialog.getSaveFileName(
            self, "Convert to", "converted.mp4",
            "MP4 video (*.mp4);;MP3 audio (*.mp3);;WebM video (*.webm)")
        if dest:
            self._tool_result(*tools.convert(self.current_source, dest))

    def tool_record_clip(self) -> None:
        if not self.current_source:
            return
        dest, _ = QFileDialog.getSaveFileName(
            self, "Record clip", "clip.mp4", "MP4 video (*.mp4)")
        if dest:
            start = self.engine.position
            self._tool_result(*tools.record_clip(
                self.current_source, start, start + 30000, dest))

    def _eq_changed(self, preset: str) -> None:
        self.settings.eq_preset = preset
        self.settings.save()

    # -- Packs, themes, customisation ---------------------------------------
    def apply_pack(self, pack: str, save: bool = True) -> None:
        config = PACKS.get(pack, PACKS["cinema"])
        self.settings.pack = pack if pack in PACKS else "cinema"
        self.library_panel.setVisible(config["library"])
        self.right_panel.setVisible(config["right_panel"])
        self.tools_box.setVisible(config["tools"])
        self.settings.control_size = config["control_size"]
        if pack == "large":
            self.set_subtitle_size(40, save=False)
        self.apply_theme(save=False)
        if save:
            self.settings.save()
        QTimer.singleShot(0, self._layout_overlays)

    def apply_theme(self, theme: str | None = None, accent: str | None = None,
                    control_size: str | None = None, save: bool = True) -> None:
        if theme in THEMES:
            self.settings.theme = theme
        if accent:
            self.settings.accent = accent
        if control_size:
            self.settings.control_size = control_size
        self.setStyleSheet(stylesheet(self.settings.theme,
                                      self.settings.accent,
                                      self.settings.control_size))
        self.eq_bars.accent = QColor(self.settings.accent)
        self.eq_bars.update()
        self.set_subtitle_size(self.settings.subtitle_size, save=False)
        if save:
            self.settings.save()

    def set_subtitle_size(self, size: int, save: bool = True) -> None:
        self.settings.subtitle_size = size
        self.subtitle_label.setStyleSheet(
            f"font-size: {size}px; font-weight: 700; "
            "background: rgba(5,8,18,0.62); color: #f8f9fc; "
            "border-radius: 14px; padding: 10px 22px;")
        if save:
            self.settings.save()
        self._layout_overlays()

    def closeEvent(self, event) -> None:
        self._save_position()
        self.settings.save()
        super().closeEvent(event)
