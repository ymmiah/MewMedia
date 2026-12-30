from pathlib import Path

from mew_media_player import tools
from mew_media_player.packs import PACKS, THEMES, stylesheet
from mew_media_player.settings import Settings


def test_settings_defaults_and_round_trip(tmp_path):
    path = tmp_path / "settings.json"
    settings = Settings.load(path)
    assert settings.pack == "cinema"
    assert settings.theme == "midnight"
    settings.pack = "pro"
    settings.save()
    assert Settings.load(path).pack == "pro"


def test_finished_media_clears_resume(tmp_path):
    settings = Settings.load(tmp_path / "s.json")
    settings.remember_position("/tmp/a.mp4", 9000, 10000, "A")
    assert settings.resume_position("/tmp/a.mp4") == 0
    assert settings.continue_watching() == []


def test_all_packs_and_themes_render():
    assert set(PACKS) == {"cinema", "minimal", "pro", "large"}
    for theme in THEMES:
        css = stylesheet(theme, "#8b5cf6", "large")
        assert "#8b5cf6" in css


def test_parse_srt_and_cue_lookup():
    cues = tools.parse_srt(
        "1\n00:00:01,000 --> 00:00:02,500\n<b>Hello</b>\n\n"
        "2\n00:00:03,000 --> 00:00:04,000\nWorld\n")
    assert cues[0] == (1000, 2500, "Hello")
    assert tools.cue_at(cues, 3500) == "World"
    assert tools.cue_at(cues, 9000) == ""


def test_snapshot_and_convert(app, tmp_path, test_video):
    snap = tmp_path / "snap.png"
    ok, message = tools.snapshot(test_video, 1000, str(snap))
    assert ok, message
    assert snap.exists() and snap.stat().st_size > 0
    converted = tmp_path / "out.webm"
    ok, message = tools.convert(test_video, str(converted))
    assert ok, message
    assert converted.exists() and converted.stat().st_size > 0


def test_record_clip_and_probe(app, tmp_path, test_video):
    clip = tmp_path / "clip.mp4"
    ok, message = tools.record_clip(test_video, 0, 2000, str(clip))
    assert ok, message
    assert clip.exists() and clip.stat().st_size > 0
    info = tools.probe(test_video)
    kinds = {s.get("codec_type") for s in info.get("streams", [])}
    assert {"video", "audio"} <= kinds


def test_scan_folder(tmp_path):
    (tmp_path / "a.mp4").write_bytes(b"x")
    (tmp_path / "b.txt").write_bytes(b"x")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.flac").write_bytes(b"x")
    found = [Path(p).name for p in tools.scan_folder(str(tmp_path))]
    assert found == ["a.mp4", "c.flac"]
