#!/usr/bin/env python3
"""Generate one or many unique rusted_jvm player attachments.

Each instance gets a fresh 64-byte flag, seed, ChaCha20 constant/key/nonce and a
rebuilt Rust -> JVM jar. The output directory contains only the player zips,
each named verbatim after its flag (no extension, no metadata files):

    out/
      flag{...}      # zip containing one file: challenge
      flag{...}
      ...

The flag is the file name, so the organizer does not need a separate answer
file; do not publish the raw names if the platform would expose them.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from artifact import (
    ROOT,
    build_jar,
    make_instance,
    verify_jar,
    write_player_zip,
)

DEFAULT_OUT = ROOT / "dist"


def generate(count: int, out_dir: Path, verify: bool) -> None:
    used_flags: set[bytes] = set()

    for index in range(1, count + 1):
        while True:
            instance = make_instance()
            if instance["flag"] not in used_flags:
                used_flags.add(instance["flag"])
                break

        jar, info = build_jar(instance["config_source"])
        if verify:
            verify_jar(jar, instance["flag"])

        flag_str = instance["flag"].decode("ascii")
        write_player_zip(out_dir / flag_str, jar.read_bytes())
        print(
            f"[{index}/{count}] {flag_str} "
            f"({len(instance['flag'])} bytes, {info['jar_bytes']} byte jar)"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--count", type=int, default=1, help="number of unique attachments"
    )
    parser.add_argument(
        "--out", type=Path, default=DEFAULT_OUT, help="output directory"
    )
    parser.add_argument(
        "--no-verify", action="store_true", help="skip runtime/static checks"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="remove and recreate the output directory if it already exists",
    )
    args = parser.parse_args()

    if args.count < 1:
        parser.error("--count must be at least 1")
    out_dir = args.out.resolve()
    protected = {
        ROOT,
        ROOT / "build",
        ROOT / "build" / "challenge",
        ROOT / "build" / "tools",
        ROOT / "build" / "private",
        ROOT / "player",
        ROOT / ".toolchain",
        ROOT / "vendor",
    }
    if out_dir in protected or out_dir in ROOT.parents:
        parser.error("refusing to use a project/source directory as --out")
    if out_dir.exists() and any(out_dir.iterdir()):
        if not args.force:
            parser.error(f"{out_dir} is not empty; pass --force to replace it")
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    try:
        generate(args.count, out_dir, verify=not args.no_verify)
    except Exception as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
