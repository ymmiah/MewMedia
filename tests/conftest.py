import os
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="session")
def app():
    application = QApplication.instance() or QApplication([])
    yield application


@pytest.fixture(scope="session")
def test_video(tmp_path_factory) -> str:
    folder = tmp_path_factory.mktemp("media")
    video = folder / "test.mp4"
    subprocess.run(
        ["ffmpeg", "-y",
         "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25:duration=6",
         "-f", "lavfi", "-i", "sine=frequency=440:duration=6",
         "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-c:a", "aac", str(video)],
        check=True, capture_output=True)
    (folder / "test.srt").write_text(
        "1\n00:00:01,000 --> 00:00:03,000\nHello from Mew.\n",
        encoding="utf-8")
    return str(video)


@pytest.fixture(scope="session")
def second_video(tmp_path_factory) -> str:
    folder = tmp_path_factory.mktemp("media2")
    video = folder / "second.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi",
         "-i", "color=c=violet:size=640x360:rate=25:duration=4",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video)],
        check=True, capture_output=True)
    return str(video)


def wait_until(app, predicate, timeout_ms=8000):
    from PySide6.QtCore import QElapsedTimer
    timer = QElapsedTimer()
    timer.start()
    while timer.elapsed() < timeout_ms:
        app.processEvents()
        if predicate():
            return True
    return predicate()
