#!/usr/bin/env python3
"""Generate one instance of the rusted_jvm challenge.

Writes ``build/challenge/src/config.rs`` (and optionally an organizer metadata
file) for a fresh random flag, ChaCha20 constant, key and nonce. The flag is
exactly 64 bytes; the ciphertext is the same length because ChaCha20 is a stream
cipher.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from challenge_common import (
    CONST_LEN,
    FLAG_LEN,
    KEY_LEN,
    NONCE_LEN,
    SEED_LEN,
    encrypt_flag,
    make_flag,
    new_secrets,
    render_config_source,
    validate_flag,
)

ROOT = Path(__file__).resolve().parent.parent.parent


def _hex_bytes(value: str, length: int, what: str) -> bytes:
    try:
        data = bytes.fromhex(value)
    except ValueError as error:
        raise SystemExit(f"error: {what} is not valid hex: {error}") from error
    if len(data) != length:
        raise SystemExit(f"error: {what} must be {length} bytes, got {len(data)}")
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--flag", help="64-byte flag (default: random)")
    parser.add_argument("--seed", help="64-byte ARX schedule seed as hex")
    parser.add_argument("--constant", help="16-byte ChaCha constant as hex")
    parser.add_argument("--key", help="32-byte ChaCha key as hex")
    parser.add_argument("--nonce", help="8-byte ChaCha nonce as hex")
    parser.add_argument(
        "--config-out",
        type=Path,
        default=ROOT / "build" / "challenge" / "src" / "config.rs",
        help="generated Rust config destination",
    )
    parser.add_argument("--meta-out", type=Path, help="write organizer metadata JSON")
    parser.add_argument(
        "--flag-out", type=Path, help="write the plaintext flag to this file"
    )
    args = parser.parse_args()

    try:
        if args.flag is None:
            flag = make_flag()
        else:
            flag = args.flag.encode("ascii", "strict")
        validate_flag(flag)
    except (UnicodeEncodeError, ValueError) as error:
        parser.error(str(error))

    random_seed, random_constant, random_key, random_nonce = new_secrets()
    seed = _hex_bytes(args.seed, SEED_LEN, "seed") if args.seed else random_seed
    constant = (
        _hex_bytes(args.constant, CONST_LEN, "constant")
        if args.constant
        else random_constant
    )
    key = _hex_bytes(args.key, KEY_LEN, "key") if args.key else random_key
    nonce = _hex_bytes(args.nonce, NONCE_LEN, "nonce") if args.nonce else random_nonce

    ciphertext = encrypt_flag(flag, constant, key, nonce)
    assert len(ciphertext) == FLAG_LEN

    args.config_out.parent.mkdir(parents=True, exist_ok=True)
    args.config_out.write_text(
        render_config_source(seed, constant, key, nonce, ciphertext),
        encoding="utf-8",
    )

    if args.flag_out:
        args.flag_out.parent.mkdir(parents=True, exist_ok=True)
        args.flag_out.write_text(flag.decode("ascii") + "\n", encoding="ascii")

    if args.meta_out:
        args.meta_out.parent.mkdir(parents=True, exist_ok=True)
        args.meta_out.write_text(
            json.dumps(
                {
                    "flag": flag.decode("ascii"),
                    "cipher": (
                        "ChaCha20 (original layout: 64-bit counter, 8-byte "
                        "nonce; custom 16-byte constant; 6-round ARX-derived "
                        "masked arrays)"
                    ),
                    "chacha_variant": "original",
                    "derivation": (
                        "6-round ARX (rotations 5/13/17/9), domains 0 and 1"
                    ),
                    "seed_hex": seed.hex(),
                    "constant_hex": constant.hex(),
                    "key_hex": key.hex(),
                    "nonce_hex": nonce.hex(),
                    "counter": 0,
                    "ciphertext_hex": ciphertext.hex(),
                    "plaintext_len": len(flag),
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    print(flag.decode("ascii"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
