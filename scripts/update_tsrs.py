"""Prepare a single Cargo update for the newest shared tsrs stable release or RC."""

import json
import os
from pathlib import Path
import re
import subprocess
from urllib.request import urlopen

from release import ROOT, cargo_metadata, tsrs_pins


RELEASE = re.compile(r"(\d+)\.(\d+)\.(\d+)(?:-rc\.(\d+))?")


def release_order(version):
    major, minor, patch, rc = RELEASE.fullmatch(version).groups()
    return int(major), int(minor), int(patch), rc is None, int(rc or 0)


def published_releases(crate):
    # All tsrs crate names are at least four ASCII characters.
    url = f"https://index.crates.io/{crate[:2]}/{crate[2:4]}/{crate}"
    with urlopen(url, timeout=30) as response:
        records = (json.loads(line) for line in response)
        return {
            row["vers"] for row in records
            if not row["yanked"] and RELEASE.fullmatch(row["vers"])
        }


def latest_shared_release(pins):
    common = set.intersection(*(published_releases(crate) for crate in pins))
    if not common:
        raise SystemExit("No non-yanked tsrs stable release or RC is shared by all direct crates")
    return max(common, key=release_order)


def update_manifest(manifest, package_version, pins, candidate):
    versions = {"version": (package_version, candidate)}
    versions.update({crate: (req, f"={candidate}") for crate, req in pins.items()})
    for key, (old, new) in versions.items():
        pattern = rf'^({re.escape(key)}[ \t]*=[ \t]*"){re.escape(old)}(")'
        manifest, count = re.subn(pattern, rf"\g<1>{new}\2", manifest, flags=re.M)
        if count != 1:
            raise SystemExit(f"Expected a single version for {key} in Cargo.toml")
    return manifest


def main():
    _, package = cargo_metadata()
    pins = tsrs_pins(package)
    current = next(iter(pins.values()))[1:]
    candidate = latest_shared_release(pins)
    if release_order(candidate) < release_order(current):
        print(f"tsrs {current} is newer than the latest shared registry release {candidate}")
        return

    tag = f"v{candidate}"
    published_tag = subprocess.run(
        ["git", "ls-remote", "--exit-code", "--refs", "origin", f"refs/tags/{tag}"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
    )
    if published_tag.returncode == 0:
        print(f"{tag} already exists")
        return
    if published_tag.returncode != 2:
        published_tag.check_returncode()

    manifest = ROOT / "Cargo.toml"
    original = manifest.read_text()
    updated = update_manifest(original, package["version"], pins, candidate)
    if updated != original:
        manifest.write_text(updated)
        try:
            subprocess.run(["cargo", "update", "--workspace"], cwd=ROOT, check=True)
        except subprocess.CalledProcessError:
            manifest.write_text(original)
            raise
    print(f"Prepared SCIP-tsrs {candidate} with tsrs {candidate}")
    if output := os.environ.get("GITHUB_OUTPUT"):
        with Path(output).open("a") as stream:
            print(f"candidate={candidate}", file=stream)


if __name__ == "__main__":
    main()
