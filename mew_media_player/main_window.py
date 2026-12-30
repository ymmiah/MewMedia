"""Mew Media Player main window.

Design: Cinema pack by default, Midnight Line style, large text,
everything customisable from central settings. The window talks
to the playback engine interface only.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtGui import QImage, QPainter
from PySide6.QtMultimedia import QVideoFrame, QVideoSink
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLabel,
    QListWidget, QMainWindow, QMessageBox, QPushButton, QSlider,
    QVBoxLayout, QWidget,
)

from . import tools
from .engine import PlaybackEngine, QtEngine
from .packs import EQ_PRESETS, PACKS, THEMES, stylesheet
from .settings import Settings

SPEEDS = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0]


class VideoSurface(QWidget):
    """Paints decoded frames directly, so the picture is visible in
    every window mode, including picture in picture."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.sink = QVideoSink(self)
        self._image = QImage()
        self.sink.videoFrameChanged.connect(self._on_frame)
        self.setMinimumSize(640, 360)
        self.setStyleSheet("background: #070a14; border-radius: 18px;")

    def _on_frame(self, frame: QVideoFrame) -> None:
        image = frame.toImage()
        if not image.isNull():
            self._image = image
            self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.GlobalColor.black)
        if not self._image.isNull():
            scaled = self._image.scaled(
                self.size(), Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation)
            x = (self.width() - scaled.width()) // 2
            y = (self.height() - scaled.height()) // 2
            painter.drawImage(x, y, scaled)
        painter.end()


def format_time(ms: int) -> str:
    seconds = max(0, ms // 1000)
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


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

        self.setWindowTitle("Mew Media Player")
        self.resize(1500, 900)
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

        # Library (left)
        self.library_panel = QFrame(objectName="panel")
        lib = QVBoxLayout(self.library_panel)
        lib.addWidget(QLabel("Library", objectName="heading"))
        lib.addWidget(QLabel("Continue watching", objectName="dim"))
        self.library_list = QListWidget()
        self.library_list.itemDoubleClicked.connect(self._library_chosen)
        lib.addWidget(self.library_list)
        lib.addWidget(QLabel("Playlist", objectName="dim"))
        self.playlist_list = QListWidget()
        self.playlist_list.itemDoubleClicked.connect(
            lambda item: self.play_index(self.playlist_list.row(item)))
        lib.addWidget(self.playlist_list)
        open_btn = QPushButton("Open media", objectName="primary")
        open_btn.clicked.connect(self.open_files)
        lib.addWidget(open_btn)
        self.library_panel.setFixedWidth(320)
        layout.addWidget(self.library_panel)

        # Player (centre)
        centre = QVBoxLayout()
        self.now_title = QLabel("Mew Media Player", objectName="title")
        self.now_detail = QLabel(
            "Open a file, folder or network stream to begin.",
            objectName="dim")
        centre.addWidget(self.now_title)
        centre.addWidget(self.now_detail)
        self.video = VideoSurface()
        centre.addWidget(self.video, stretch=1)
        self.subtitle_label = QLabel("", alignment=Qt.AlignmentFlag.AlignCenter)
        self.subtitle_label.setWordWrap(True)
        self.subtitle_label.setVisible(False)
        centre.addWidget(self.subtitle_label)
        self.chapter_label = QLabel("", objectName="dim")
        centre.addWidget(self.chapter_label)

        self.seek_slider = QSlider(Qt.Orientation.Horizontal)
        self.seek_slider.sliderPressed.connect(
            lambda: setattr(self, "_seeking", True))
        self.seek_slider.sliderReleased.connect(self._seek_released)
        centre.addWidget(self.seek_slider)

        controls = QHBoxLayout()
        self.prev_btn = QPushButton("⏮", objectName="round")
        self.back_btn = QPushButton("−10s", objectName="round")
        self.play_btn = QPushButton("▶", objectName="primary")
        self.fwd_btn = QPushButton("+10s", objectName="round")
        self.next_btn = QPushButton("⏭", objectName="round")
        self.prev_btn.clicked.connect(lambda: self.play_index(self.current_index - 1))
        self.next_btn.clicked.connect(lambda: self.play_index(self.current_index + 1))
        self.back_btn.clicked.connect(lambda: self.engine.seek(self.engine.position - 10000))
        self.fwd_btn.clicked.connect(lambda: self.engine.seek(self.engine.position + 10000))
        self.play_btn.clicked.connect(self.toggle_play)
        for btn in (self.prev_btn, self.back_btn, self.play_btn,
                    self.fwd_btn, self.next_btn):
            controls.addWidget(btn)
        self.time_label = QLabel("0:00 / 0:00")
        controls.addWidget(self.time_label)
        controls.addStretch(1)
        self.speed_combo = QComboBox()
        self.speed_combo.addItems([f"{s:g}×" for s in SPEEDS])
        self.speed_combo.setCurrentIndex(
            SPEEDS.index(self.settings.speed) if self.settings.speed in SPEEDS else 2)
        self.speed_combo.currentIndexChanged.connect(
            lambda i: self.set_speed(SPEEDS[i]))
        controls.addWidget(QLabel("Speed"))
        controls.addWidget(self.speed_combo)
        controls.addWidget(QLabel("Volume"))
        self.volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setFixedWidth(160)
        self.volume_slider.valueChanged.connect(self.set_volume)
        controls.addWidget(self.volume_slider)
        self.pip_btn = QPushButton("Picture in picture")
        self.pip_btn.clicked.connect(self.toggle_pip)
        controls.addWidget(self.pip_btn)
        self.full_btn = QPushButton("⛶", objectName="round")
        self.full_btn.clicked.connect(self.toggle_fullscreen)
        controls.addWidget(self.full_btn)
        centre.addLayout(controls)
        layout.addLayout(centre, stretch=1)

        # Tracks, tools, AutoMoto (right)
        self.right_panel = QFrame(objectName="panel")
        right = QVBoxLayout(self.right_panel)
        right.addWidget(QLabel("Tracks and tools", objectName="heading"))
        right.addWidget(QLabel("Audio track", objectName="dim"))
        self.audio_combo = QComboBox()
        self.audio_combo.currentIndexChanged.connect(self.engine.set_audio_track)
        right.addWidget(self.audio_combo)
        right.addWidget(QLabel("Subtitle track", objectName="dim"))
        self.subtitle_combo = QComboBox()
        self.subtitle_combo.currentIndexChanged.connect(
            self.engine.set_subtitle_track)
        right.addWidget(self.subtitle_combo)
        right.addWidget(QLabel("Equaliser preset", objectName="dim"))
        self.eq_combo = QComboBox()
        self.eq_combo.addItems(EQ_PRESETS)
        self.eq_combo.setCurrentText(self.settings.eq_preset)
        self.eq_combo.setToolTip(
            "Preset is saved centrally. Audio processing arrives with "
            "the libmpv engine; it is not applied by this backend yet.")
        self.eq_combo.currentTextChanged.connect(self._eq_changed)
        right.addWidget(self.eq_combo)
        self.tools_box = QWidget()
        tools_layout = QVBoxLayout(self.tools_box)
        for label, slot in (("Snapshot", self.tool_snapshot),
                            ("Convert…", self.tool_convert),
                            ("Record clip…", self.tool_record_clip)):
            btn = QPushButton(label)
            btn.clicked.connect(slot)
            tools_layout.addWidget(btn)
        right.addWidget(self.tools_box)
        right.addStretch(1)
        automoto = QFrame(objectName="panel")
        auto_layout = QVBoxLayout(automoto)
        auto_layout.addWidget(QLabel("AutoMoto", objectName="heading"))
        auto_note = QLabel(
            "Coming with MewOS. Summarise and clip by voice will live "
            "here; nothing is faked in this version.", objectName="dim")
        auto_note.setWordWrap(True)
        auto_layout.addWidget(auto_note)
        right.addWidget(automoto)
        self.right_panel.setFixedWidth(320)
        layout.addWidget(self.right_panel)

        self.setCentralWidget(root)
        self.engine.set_video_output(self.video.sink)

    def _build_menus(self) -> None:
        media = self.menuBar().addMenu("Media")
        for label, slot, shortcut in (
                ("Open file…", self.open_files, "Ctrl+O"),
                ("Open folder…", self.open_folder, "Ctrl+Shift+O"),
                ("Open network stream…", self.open_stream, "Ctrl+N")):
            action = QAction(label, self, shortcut=QKeySequence(shortcut))
            action.triggered.connect(slot)
            media.addAction(action)

        view = self.menuBar().addMenu("View")
        pack_menu = view.addMenu("Player pack")
        for key, pack in PACKS.items():
            action = QAction(pack["name"], self)
            action.triggered.connect(lambda _c=False, k=key: self.apply_pack(k))
            pack_menu.addAction(action)
        theme_menu = view.addMenu("Theme")
        for key, theme in THEMES.items():
            action = QAction(theme["name"], self)
            action.triggered.connect(lambda _c=False, k=key: self.apply_theme(k))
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
            self.library_list.addItem(
                f"{item['title']}\n{format_time(left)} left")
            self.library_list.item(self.library_list.count() - 1).setData(
                Qt.ItemDataRole.UserRole, item["path"])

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
            "Chapters: " + " • ".join(c["title"] for c in chapters)
            if chapters else "")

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
                QMessageBox.information(self, "Open folder",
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

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def toggle_pip(self) -> None:
        """Picture in picture: move the video into a small always-on-top
        window and back. The engine keeps playing throughout."""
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
            pip.resize(560, 340)
            pip.show()
            self._pip_window = pip
        else:
            centre = self.centralWidget().layout().itemAt(1).layout()
            centre.insertWidget(2, self.video)
            self._pip_window.close()
            self._pip_window = None

    def _on_state(self, state: str) -> None:
        self.play_btn.setText("⏸" if state == "playing" else "▶")

    def _on_position(self, position_ms: int) -> None:
        if not self._seeking:
            self.seek_slider.setValue(position_ms)
        self.time_label.setText(
            f"{format_time(position_ms)} / {format_time(self.engine.duration)}")
        if self.cues:
            text = tools.cue_at(self.cues, position_ms)
            self.subtitle_label.setText(text)
            self.subtitle_label.setVisible(bool(text))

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
        QMessageBox.information(self, "Mew Media Player",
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
        self.set_subtitle_size(self.settings.subtitle_size, save=False)
        if save:
            self.settings.save()

    def set_subtitle_size(self, size: int, save: bool = True) -> None:
        self.settings.subtitle_size = size
        self.subtitle_label.setStyleSheet(
            f"font-size: {size}px; font-weight: 650; "
            "background: rgba(0,0,0,0.55); color: white; "
            "border-radius: 12px; padding: 6px;")
        if save:
            self.settings.save()

    def closeEvent(self, event) -> None:
        self._save_position()
        self.settings.save()
        super().closeEvent(event)
