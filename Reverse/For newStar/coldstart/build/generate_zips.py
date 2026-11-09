#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import hashlib
import os
import secrets
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

BUILD = Path(__file__).resolve().parent
PROJECT = BUILD.parent
PLAYER = PROJECT / "player"
CHALLENGE = BUILD / "challenge"
WEB = BUILD / "web"
TARGET = BUILD / "target"
DEFAULT_OUT = PROJECT / "upload"

sys.path.insert(0, str(BUILD / "tools"))

from challenge_common import (  # noqa: E402
    CIPHER_LEN,
    IV_LEN,
    KEY_LEN,
    aes_cbc_encrypt,
    make_flag,
    render_table_source,
)


def build_env() -> dict[str, str]:
    env = os.environ.copy()
    cargo = shutil.which("cargo")

    for root in (PROJECT.parent / ".toolchain", BUILD / ".toolchain"):
        local_cargo = root / "cargo" / "bin" / "cargo"
        if local_cargo.is_file():
            env["RUSTUP_HOME"] = str(root / "rustup")
            env["CARGO_HOME"] = str(root / "cargo")
            env["PATH"] = f"{local_cargo.parent}:{env.get('PATH', '')}"
            cargo = str(local_cargo)
            break

    if cargo is None:
        raise RuntimeError("cargo not found; install Rust and the wasm32-unknown-unknown target")
    env["CARGO_TARGET_DIR"] = str(TARGET)
    env["CARGO"] = cargo
    return env


def build_wasm(key: bytes, iv: bytes, ciphertext: bytes) -> Path:
    table_path = CHALLENGE / "src" / "tables.rs"
    table_path.write_text(render_table_source(key, iv, ciphertext), encoding="utf-8")

    env = build_env()
    result = subprocess.run(
        [
            env["CARGO"],
            "build",
            "--quiet",
            "--manifest-path",
            str(CHALLENGE / "Cargo.toml"),
            "--release",
            "--target",
            "wasm32-unknown-unknown",
        ],
        cwd=BUILD,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "cargo build failed:\n" + result.stderr.decode("utf-8", "replace")
        )

    wasm = TARGET / "wasm32-unknown-unknown" / "release" / "wasm_flag_checker.wasm"
    if not wasm.is_file():
        raise RuntimeError(f"cargo did not produce {wasm}")
    return wasm


def handout_html(wasm: bytes, challenge_id: str) -> str:
    html = (WEB / "index.html").read_text(encoding="utf-8")
    css = (WEB / "style.css").read_text(encoding="utf-8")
    js = (WEB / "app.js").read_text(encoding="utf-8").replace("</script", "<\\/script")
    payload = base64.b64encode(wasm).decode("ascii")

    html = html.replace(
        '<link rel="stylesheet" href="style.css">',
        f"<style>\n{css}\n  </style>",
    )
    html = html.replace(
        '<script src="app.js"></script>',
        (
            '<script id="wasm-data" type="application/octet-stream">'
            f"{payload}</script>\n"
            f"  <script>\n{js}\n  </script>"
        ),
    )
    html = html.replace(
        '<meta name="description"',
        f'<meta name="challenge-id" content="{challenge_id}">\n  <meta name="description"',
        1,
    )

    if 'href="style.css"' in html or 'src="app.js"' in html:
        raise RuntimeError("handout template still references external assets")
    if 'id="wasm-data"' not in html:
        raise RuntimeError("wasm payload was not embedded in the handout")
    return html


def generate(count: int, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    for index in range(1, count + 1):
        flag = make_flag()
        flag_str = flag.decode("ascii")
        challenge_id = "coldstart-" + hashlib.sha256(flag).hexdigest()[:8]

        key = secrets.token_bytes(KEY_LEN)
        iv = secrets.token_bytes(IV_LEN)
        ciphertext = aes_cbc_encrypt(flag, key, iv)
        if len(ciphertext) != CIPHER_LEN:
            raise RuntimeError("unexpected ciphertext length")

        wasm = build_wasm(key, iv, ciphertext)
        zip_path = out_dir / flag_str
        with zipfile.ZipFile(
            zip_path,
            "w",
            compression=zipfile.ZIP_DEFLATED,
            compresslevel=9,
        ) as archive:
            archive.writestr("index.html", handout_html(wasm.read_bytes(), challenge_id))

        print(f"[{index}/{count}] {zip_path}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=1, help="number of unique zips")
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT,
        help=f"output folder, relative paths are under the package root (default: {DEFAULT_OUT})",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="remove and recreate a non-empty output folder",
    )
    args = parser.parse_args()

    if args.count < 1:
        parser.error("--count must be at least 1")

    out_dir = args.out.resolve() if args.out.is_absolute() else (PROJECT / args.out).resolve()
    protected = {PROJECT, BUILD, PLAYER, CHALLENGE, WEB, BUILD / "tools"}
    if out_dir in protected or out_dir in PROJECT.parents:
        parser.error("refusing to write into a project/source directory")
    if out_dir == PLAYER or PLAYER in out_dir.parents:
        parser.error("refusing to write into player/; existing player/attachment.zip is preserved")

    if out_dir.exists() and any(out_dir.iterdir()):
        if not args.force:
            parser.error(f"{out_dir} is not empty; pass --force or choose a new --out")
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    try:
        generate(args.count, out_dir)
    except Exception as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
