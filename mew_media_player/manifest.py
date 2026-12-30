"""Central Mewlith module manifest loading and validation.

Every Mewlith module ships the same ``module.json`` shape.  The
registry, MewOS Update Centre, and Mewlith on Windows, macOS and
Linux can therefore read a module without module-specific code.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from . import __version__

REQUIRED_FIELDS = {
    "schema_version",
    "id",
    "name",
    "version",
    "centre_version_needed",
    "entry_point",
    "health_check",
    "channels",
    "systems",
    "licence",
    "repo",
}
ALLOWED_CHANNELS = {"preview", "stable"}
ALLOWED_SYSTEMS = {"mewos", "windows", "macos", "linux"}
_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
_ID_RE = re.compile(r"^[a-z][a-z0-9-]*$")
_CONSTRAINT_RE = re.compile(r"^(>=|<=|>|<|==)\d+\.\d+\.\d+$")


class ManifestError(ValueError):
    """Raised when a module manifest is missing or invalid."""


def validate_manifest(data: Any) -> dict[str, Any]:
    """Validate *data* and return it unchanged when valid."""
    if not isinstance(data, dict):
        raise ManifestError("Manifest must be a JSON object.")

    missing = sorted(REQUIRED_FIELDS - data.keys())
    if missing:
        raise ManifestError(f"Manifest is missing: {', '.join(missing)}")
    if data["schema_version"] != 1:
        raise ManifestError("Only manifest schema_version 1 is supported.")
    if not isinstance(data["id"], str) or not _ID_RE.fullmatch(data["id"]):
        raise ManifestError("Manifest id must be a lowercase module id.")
    if not isinstance(data["name"], str) or not data["name"].strip():
        raise ManifestError("Manifest name must not be empty.")
    if not isinstance(data["version"], str) or not _VERSION_RE.fullmatch(data["version"]):
        raise ManifestError("Manifest version must look like 1.2.3.")

    centre = data["centre_version_needed"]
    if not isinstance(centre, str) or not centre.strip():
        raise ManifestError("centre_version_needed must not be empty.")
    for part in centre.split(","):
        if not _CONSTRAINT_RE.fullmatch(part.strip()):
            raise ManifestError(
                "centre_version_needed must use constraints such as >=0.1.0,<1.0.0."
            )

    if not isinstance(data["entry_point"], str) or not data["entry_point"].strip():
        raise ManifestError("entry_point must not be empty.")
    health = data["health_check"]
    if (
        not isinstance(health, list)
        or not health
        or not all(isinstance(part, str) and part for part in health)
    ):
        raise ManifestError("health_check must be a non-empty list of command parts.")

    for field, allowed in (
        ("channels", ALLOWED_CHANNELS),
        ("systems", ALLOWED_SYSTEMS),
    ):
        values = data[field]
        if (
            not isinstance(values, list)
            or not values
            or len(set(values)) != len(values)
            or not set(values).issubset(allowed)
        ):
            raise ManifestError(
                f"{field} must be a unique list chosen from: {', '.join(sorted(allowed))}."
            )

    if data["licence"] != "AGPL-3.0-only":
        raise ManifestError("This module must declare AGPL-3.0-only.")
    if not isinstance(data["repo"], str) or not data["repo"].startswith("https://"):
        raise ManifestError("repo must be an https URL.")
    return data


def load_manifest(path: str | Path | None = None) -> dict[str, Any]:
    """Load and validate ``module.json``.

    With no path, look beside the package first (source checkout or
    module package), then in the current directory.
    """
    candidates = (
        [Path(path)]
        if path is not None
        else [Path(__file__).resolve().parents[1] / "module.json", Path.cwd() / "module.json"]
    )
    for candidate in candidates:
        if candidate.is_file():
            try:
                return validate_manifest(json.loads(candidate.read_text(encoding="utf-8")))
            except json.JSONDecodeError as exc:
                raise ManifestError(f"Manifest is not valid JSON: {candidate}") from exc
    raise ManifestError("module.json was not found.")


def health_check(path: str | Path | None = None) -> dict[str, Any]:
    """Return a small, exact health result for the Update Centre."""
    manifest = load_manifest(path)
    version_matches = manifest["version"] == __version__
    return {
        "module": manifest["id"],
        "version": manifest["version"],
        "package_version": __version__,
        "checks": {"manifest_valid": True, "version_matches_package": version_matches},
        "passed": 1 + int(version_matches),
        "failed": 0 if version_matches else 1,
        "ok": version_matches,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate the Mew Media Player module manifest.")
    parser.add_argument("--manifest", help="Path to module.json")
    parser.add_argument("--health-check", action="store_true", help="Run the module health check")
    args = parser.parse_args()
    result = health_check(args.manifest) if args.health_check else load_manifest(args.manifest)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if not args.health_check or result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
