"""Check or bump the version across all plugin and marketplace manifests."""

import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]

PLUGIN_MANIFESTS = (
    ".antigravity-plugin/plugin.json",
    ".claude-plugin/plugin.json",
    ".codex-plugin/plugin.json",
    ".cursor-plugin/plugin.json",
    ".plugin/plugin.json",
    "integrations/gemini/gemini-extension.json",
)

MARKETPLACE_MANIFESTS = (
    ".claude-plugin/marketplace.json",
    ".agents/plugins/marketplace.json",
)

SEMVER_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
VERSION_FIELD_RE = re.compile(r'("version"\s*:\s*")([^"]*)(")')


def parse_semver(value):
    """Parse a strict X.Y.Z semantic version string into integer components."""
    match = SEMVER_RE.fullmatch(value)
    if not match:
        raise ValueError(f"Invalid semantic version: {value!r} (expected X.Y.Z)")
    return tuple(int(part) for part in match.groups())


def read_manifest_versions(path, *, is_marketplace):
    """Return (key_path, version_value) pairs for a plugin or marketplace manifest."""
    data = json.loads(path.read_text(encoding="utf-8"))
    entries = [("version", data.get("version"))]
    if is_marketplace:
        metadata = data.get("metadata")
        if isinstance(metadata, dict) and "version" in metadata:
            entries.append(("metadata.version", metadata.get("version")))
        for index, plugin in enumerate(data.get("plugins", [])):
            if isinstance(plugin, dict):
                entries.append((f"plugins[{index}].version", plugin.get("version")))
    return entries


def collect_versions(root=ROOT):
    """Collect all manifest version entries relative to root."""
    collected = {}
    for rel_path in PLUGIN_MANIFESTS:
        for key, value in read_manifest_versions(root / rel_path, is_marketplace=False):
            collected[(rel_path, key)] = value
    for rel_path in MARKETPLACE_MANIFESTS:
        for key, value in read_manifest_versions(root / rel_path, is_marketplace=True):
            collected[(rel_path, key)] = value
    return collected


def validate_versions(root=ROOT):
    """Verify all plugin and marketplace manifests share one valid X.Y.Z version."""
    collected = collect_versions(root)
    invalid = []
    unique = set()
    for (rel_path, key), value in collected.items():
        if not isinstance(value, str) or not SEMVER_RE.fullmatch(value):
            invalid.append(f"{rel_path}:{key}={value!r}")
        else:
            unique.add(value)
    if invalid:
        raise ValueError("Invalid or missing version fields: " + ", ".join(invalid))
    if len(unique) != 1:
        details = ", ".join(f"{path}:{key}={val}" for (path, key), val in collected.items())
        raise ValueError(f"Manifest versions are out of sync: {details}")
    return next(iter(unique))


def resolve_target_version(target, root=ROOT):
    """Resolve 'patch', 'minor', 'major', or an explicit X.Y.Z version."""
    if target in ("patch", "minor", "major"):
        current = validate_versions(root)
        major, minor, patch = parse_semver(current)
        if target == "major":
            return f"{major + 1}.0.0"
        if target == "minor":
            return f"{major}.{minor + 1}.0"
        return f"{major}.{minor}.{patch + 1}"
    parse_semver(target)
    return target


def write_manifest_version(path, target_version, *, is_marketplace):
    """Update all version fields in a manifest while preserving existing formatting."""
    original = path.read_text(encoding="utf-8")
    expected_keys = [key for key, _ in read_manifest_versions(path, is_marketplace=is_marketplace)]
    updated, count = VERSION_FIELD_RE.subn(rf"\g<1>{target_version}\g<3>", original)
    if count != len(expected_keys):
        raise ValueError(
            f"Expected {len(expected_keys)} version field(s) in {path}, updated {count}"
        )
    # Re-parse to confirm every expected key now holds target_version in valid JSON.
    parsed = json.loads(updated)
    if parsed.get("version") != target_version:
        raise ValueError(f"Failed to update top-level version in {path}")
    if is_marketplace:
        metadata = parsed.get("metadata")
        if isinstance(metadata, dict) and "version" in metadata and metadata["version"] != target_version:
            raise ValueError(f"Failed to update metadata.version in {path}")
        for index, plugin in enumerate(parsed.get("plugins", [])):
            if plugin.get("version") != target_version:
                raise ValueError(f"Failed to update plugins[{index}].version in {path}")
    if updated != original:
        path.write_text(updated, encoding="utf-8")


def bump_all(target, root=ROOT):
    """Update every plugin and marketplace manifest to the resolved target version."""
    target_version = resolve_target_version(target, root)
    for rel_path in PLUGIN_MANIFESTS:
        write_manifest_version(root / rel_path, target_version, is_marketplace=False)
    for rel_path in MARKETPLACE_MANIFESTS:
        write_manifest_version(root / rel_path, target_version, is_marketplace=True)
    return target_version


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "target",
        nargs="?",
        help="Bump level ('patch', 'minor', 'major') or explicit X.Y.Z version",
    )
    group.add_argument(
        "--check",
        action="store_true",
        help="Verify all plugin and marketplace manifests share one valid version",
    )
    args = parser.parse_args(argv)
    try:
        if args.check:
            version = validate_versions(ROOT)
            print(version)
            return 0
        version = bump_all(args.target, ROOT)
        print(version)
        return 0
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
