from conftest import wait_until

from mew_media_player.main_window import MainWindow, format_time
from mew_media_player.settings import Settings


def make_window(tmp_path):
    settings = Settings.load(tmp_path / "settings.json")
    return MainWindow(settings=settings)


def test_format_time():
    assert format_time(0) == "0:00"
    assert format_time(754000) == "12:34"
    assert format_time(3723000) == "1:02:03"


def test_playback_state_and_duration(app, tmp_path, test_video):
    window = make_window(tmp_path)
    window.set_playlist([test_video], play=True)
    assert wait_until(app, lambda: window.engine.state == "playing")
    assert wait_until(app, lambda: window.engine.duration > 0)
    assert 5000 <= window.engine.duration <= 7000
    window.engine.pause()
    assert wait_until(app, lambda: window.engine.state == "paused")
    window.close()


def test_seek_volume_speed(app, tmp_path, test_video):
    window = make_window(tmp_path)
    window.set_playlist([test_video], play=True)
    assert wait_until(app, lambda: window.engine.duration > 0)
    window.engine.seek(3000)
    assert wait_until(app, lambda: window.engine.position >= 2500)
    window.set_volume(35)
    assert window.engine.volume == 35
    window.set_speed(1.5)
    assert window.engine.speed == 1.5
    window.close()


def test_playlist_advance(app, tmp_path, test_video, second_video):
    window = make_window(tmp_path)
    window.set_playlist([test_video, second_video], play=True)
    assert wait_until(app, lambda: window.current_index == 0)
    window.play_index(1)
    assert window.current_index == 1
    assert window.current_source == second_video
    window.play_index(5)  # out of range: no crash, no change
    assert window.current_index == 1
    window.close()


def test_resume_save_and_load(app, tmp_path, test_video):
    window = make_window(tmp_path)
    window.set_playlist([test_video], play=True)
    assert wait_until(app, lambda: window.engine.duration > 0)
    window.engine.seek(2000)
    assert wait_until(app, lambda: window.engine.position >= 1500)
    window._save_position()
    reloaded = Settings.load(tmp_path / "settings.json")
    assert reloaded.resume_position(test_video) >= 1500
    assert reloaded.continue_watching()[0]["path"] == test_video
    window.close()


def test_pack_and_theme_switching(app, tmp_path):
    window = make_window(tmp_path)
    window.apply_pack("minimal")
    assert not window.library_panel.isVisibleTo(window)
    assert not window.right_panel.isVisibleTo(window)
    window.apply_pack("cinema")
    assert window.library_panel.isVisibleTo(window)
    window.apply_pack("large")
    assert window.settings.control_size == "extra-large"
    assert window.settings.subtitle_size == 40
    window.apply_theme("violet", accent="#14b8a6")
    assert window.settings.theme == "violet"
    assert "#14b8a6" in window.styleSheet()
    reloaded = Settings.load(tmp_path / "settings.json")
    assert reloaded.pack == "large"
    assert reloaded.theme == "violet"
    window.close()


def test_sidecar_subtitle_loaded(app, tmp_path, test_video):
    window = make_window(tmp_path)
    window.set_playlist([test_video], play=True)
    assert window.cues == [(1000, 3000, "Hello from Mew.")]
    window.close()
