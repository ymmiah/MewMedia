import copy
import json
from pathlib import Path

import pytest

from mew_media_player import __version__
from mew_media_player.manifest import ManifestError, health_check, load_manifest, validate_manifest

ROOT = Path(__file__).resolve().parents[1]


def test_real_manifest_is_valid_and_matches_package():
    manifest = load_manifest(ROOT / "module.json")
    assert manifest["id"] == "media"
    assert manifest["name"] == "Mew Media Player"
    assert manifest["version"] == __version__ == "0.1.1"
    assert manifest["licence"] == "AGPL-3.0-only"
    assert manifest["repo"] == "https://github.com/ymmiah/MewMedia"
    assert manifest["systems"] == ["mewos", "windows", "macos", "linux"]


def test_health_check_reports_exact_counts():
    result = health_check(ROOT / "module.json")
    assert result == {
        "module": "media",
        "version": "0.1.1",
        "package_version": "0.1.1",
        "checks": {"manifest_valid": True, "version_matches_package": True},
        "passed": 2,
        "failed": 0,
        "ok": True,
    }


@pytest.mark.parametrize(
    "change",
    [
        lambda m: m.pop("entry_point"),
        lambda m: m.update(version="0.1"),
        lambda m: m.update(centre_version_needed="newest"),
        lambda m: m.update(channels=["nightly"]),
        lambda m: m.update(systems=["mewos", "mewos"]),
        lambda m: m.update(health_check=[]),
    ],
)
def test_invalid_manifest_is_refused(change):
    manifest = copy.deepcopy(load_manifest(ROOT / "module.json"))
    change(manifest)
    with pytest.raises(ManifestError):
        validate_manifest(manifest)


def test_manifest_file_is_plain_json():
    data = json.loads((ROOT / "module.json").read_text(encoding="utf-8"))
    assert data["health_check"] == [
        "python",
        "-m",
        "mew_media_player.manifest",
        "--health-check",
    ]
