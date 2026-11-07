#!/usr/bin/env python3
"""Build one self-contained rusted_jvm instance for the sample handout.

Outputs:
    player/attachment.zip            single extensionless `challenge` jar
    build/private/flag.txt           organizer answer
    build/private/challenge.jar      organizer copy of the artifact
    build/private/meta.json          flag + ChaCha20/ARX material + hashes
    build/challenge/src/config.rs    source copy matching the built instance
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from artifact import (
    INNER_ARTIFACT,
    PRIVATE_ARTIFACT,
    ROOT,
    build_jar,
    make_instance,
    meta_json,
    verify_jar,
    write_player_zip,
)

DEFAULT_PLAYER = ROOT / "player" / "attachment.zip"
DEFAULT_PRIVATE = ROOT / "build" / "private"
DEFAULT_CONFIG = ROOT / "build" / "challenge" / "src" / "config.rs"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--flag", help="explicit 64-byte flag (default: random)")
    parser.add_argument("--player-out", type=Path, default=DEFAULT_PLAYER)
    parser.add_argument("--private-dir", type=Path, default=DEFAULT_PRIVATE)
    parser.add_argument("--config-out", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--no-verify", action="store_true")
    args = parser.parse_args()

    flag = args.flag.encode("ascii", "strict") if args.flag else None
    try:
        instance = make_instance(flag)
        jar, info = build_jar(instance["config_source"])
        if not args.no_verify:
            verify_jar(jar, instance["flag"])
    except Exception as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    args.config_out.parent.mkdir(parents=True, exist_ok=True)
    args.config_out.write_text(instance["config_source"], encoding="utf-8")

    jar_bytes = jar.read_bytes()
    write_player_zip(args.player_out, jar_bytes)

    args.private_dir.mkdir(parents=True, exist_ok=True)
    (args.private_dir / "flag.txt").write_text(
        instance["flag"].decode("ascii") + "\n", encoding="ascii"
    )
    (args.private_dir / PRIVATE_ARTIFACT).write_bytes(jar_bytes)
    try:
        attachment = str(args.player_out.relative_to(ROOT))
    except ValueError:
        attachment = str(args.player_out)
    (args.private_dir / "meta.json").write_text(
        json.dumps(
            meta_json(
                instance,
                {
                    "id": "demo",
                    "attachment": attachment,
                    "inner_file": INNER_ARTIFACT,
                    "jar_bytes": info["jar_bytes"],
                    "jar_sha256": info["jar_sha256"],
                },
            ),
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    print(f"flag:      {instance['flag'].decode('ascii')}")
    print(f"handout:   {args.player_out}")
    print(f"answer:    {args.private_dir / 'flag.txt'}")
    print(f"jar:       {info['jar_bytes']} bytes sha256={info['jar_sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
