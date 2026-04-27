#!/usr/bin/env python3
"""Local verifier for the matrix256-corpus image.

Pulls (or uses an already-pulled) matrix256-corpus image, extracts each ISO
to a working directory, loop-mounts it read-only, runs the matrix256v1
reference implementation against the mount, and compares the digest to
the expected value in corpus.lock.json. Cleans up mounts on exit.

Requires:
    - root (loop mount).
    - docker (or compatible runtime accessible as `docker`).
    - the matrix256-py reference implementation, either pip-installed or
      checked out as a sibling directory of this repo (i.e.,
      ../matrix256-py/matrix256/v1.py).

Not run in CI (today). Useful for local sanity-checking a freshly built
image before pushing a tag.

Usage:
    sudo python3 verify_corpus.py
    sudo python3 verify_corpus.py --image ghcr.io/shitwolfymakes/matrix256-corpus:sha-abc1234
    sudo python3 verify_corpus.py --keep-extracted   # don't delete /tmp dir on exit
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
SIBLING_PY_REPO = THIS_DIR.parent / "matrix256-py"
if SIBLING_PY_REPO.exists():
    sys.path.insert(0, str(SIBLING_PY_REPO))

try:
    from matrix256 import v1
except ImportError as exc:
    sys.stderr.write(
        "error: cannot import matrix256.v1.\n"
        f"tried adding {SIBLING_PY_REPO} to sys.path.\n"
        "install the matrix256 package or check out matrix256-py as a\n"
        "sibling of this directory.\n"
        f"underlying error: {exc}\n"
    )
    sys.exit(2)


def _run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, **kw)


def _extract(image: str, dest: Path) -> None:
    cid = subprocess.check_output(["docker", "create", image]).decode().strip()
    try:
        _run(["docker", "cp", f"{cid}:/corpus/.", str(dest)])
    finally:
        _run(["docker", "rm", cid], stdout=subprocess.DEVNULL)


def _mount(iso: Path, mountpoint: Path) -> None:
    mountpoint.mkdir(parents=True, exist_ok=True)
    _run(["mount", "-o", "loop,ro", str(iso), str(mountpoint)])


def _umount(mountpoint: Path) -> None:
    subprocess.run(["umount", str(mountpoint)], check=False)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--image", default="ghcr.io/shitwolfymakes/matrix256-corpus:latest")
    p.add_argument("--keep-extracted", action="store_true")
    args = p.parse_args()

    if os.geteuid() != 0:
        sys.stderr.write("error: this script must run as root (loop mount).\n")
        return 2

    with (THIS_DIR / "corpus.lock.json").open() as f:
        lock = json.load(f)

    work = Path(tempfile.mkdtemp(prefix="matrix256_corpus_"))
    extracted = work / "extracted"
    extracted.mkdir()
    mounts = work / "mnt"
    mounts.mkdir()
    mountpoints: list[Path] = []
    failures = 0

    try:
        print(f"extracting {args.image} -> {extracted}")
        _extract(args.image, extracted)

        for iso in lock["isos"]:
            name = iso["name"]
            iso_path = extracted / f"{name}.iso"
            if not iso_path.exists():
                print(f"FAIL  {name}  missing {iso_path}")
                failures += 1
                continue

            mp = mounts / name
            mountpoints.append(mp)
            print(f"mounting {iso_path} -> {mp}")
            _mount(iso_path, mp)

            digest = v1.fingerprint(mp)
            expected = iso["matrix256v1_expected"]
            if digest == expected:
                print(f"PASS  {name}  {digest}")
            else:
                print(f"FAIL  {name}")
                print(f"      expected: {expected}")
                print(f"      observed: {digest}")
                failures += 1
    finally:
        for mp in mountpoints:
            _umount(mp)
        if not args.keep_extracted:
            shutil.rmtree(work, ignore_errors=True)
        else:
            print(f"\nkept extracted artifacts at {work}")

    if failures:
        print(f"\n{failures} failure(s)")
        return 1
    print("\nall corpus entries pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
