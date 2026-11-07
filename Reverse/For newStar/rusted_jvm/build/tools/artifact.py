"""Build and package helpers shared by build.sh and tools/generate.py."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import zipfile
from pathlib import Path

from challenge_common import (
    encrypt_flag,
    new_secrets,
    render_config_source,
    validate_flag,
)

ROOT = Path(__file__).resolve().parent.parent.parent
BUILD = ROOT / "build"
CHALLENGE = BUILD / "challenge"
LOCAL_CARGO = ROOT / ".toolchain" / "cargo" / "bin" / "cargo"
BACKEND = ROOT / "vendor" / "rustc_codegen_jvm"
WORK = BUILD / "work"
TARGET = BUILD / "target"

INNER_ARTIFACT = "challenge"       # file name inside the player zip
PRIVATE_ARTIFACT = "challenge.jar"  # organizer copy / build output

RUNTIME_PREFIXES = (
    "org/rustlang/",
    "compiler_builtins/",
    "hashbrown/",
    "rustc_demangle/",
    "std_detect/",
    "panic_unwind/",
)


def build_env() -> dict[str, str]:
    env = os.environ.copy()
    if LOCAL_CARGO.is_file():
        toolchain = ROOT / ".toolchain"
        env["RUSTUP_HOME"] = str(toolchain / "rustup")
        env["CARGO_HOME"] = str(toolchain / "cargo")
        env["PATH"] = f"{LOCAL_CARGO.parent}:{env.get('PATH', '')}"
    if BACKEND.is_dir():
        env["CARGO_JVM_BACKEND_PATH"] = str(BACKEND)
    env["CARGO_TARGET_DIR"] = str(TARGET)
    return env


def _cargo() -> str:
    return str(LOCAL_CARGO) if LOCAL_CARGO.is_file() else "cargo"


def build_jar(config_source: str, work_dir: Path = WORK) -> tuple[Path, dict]:
    """Build one challenge jar from a rendered config.rs and return its path."""
    crate = work_dir / "challenge"
    if crate.exists():
        shutil.rmtree(crate)
    shutil.copytree(CHALLENGE, crate, ignore=shutil.ignore_patterns("target"))
    (crate / "src" / "config.rs").write_text(config_source, encoding="utf-8")

    jar_out = work_dir / PRIVATE_ARTIFACT
    if jar_out.exists():
        jar_out.unlink()
    command = [
        _cargo(),
        "jvm",
        "package",
        "--release",
        "--output",
        str(jar_out),
    ]
    result = subprocess.run(
        command,
        cwd=crate,
        env=build_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )
    if result.returncode != 0 or not jar_out.is_file():
        raise RuntimeError(
            "cargo jvm package failed:\n"
            + (result.stderr or result.stdout).strip()
        )
    return jar_out, {
        "jar_sha256": hashlib.sha256(jar_out.read_bytes()).hexdigest(),
        "jar_bytes": jar_out.stat().st_size,
    }


def run_verifier(jar: Path, candidate: bytes) -> str:
    result = subprocess.run(
        ["java", "-jar", str(jar)],
        input=candidate,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"java -jar {jar} failed:\n{result.stderr.decode('utf-8', 'replace')}"
        )
    return result.stdout.decode("utf-8", "replace").strip()


def verify_jar(jar: Path, flag: bytes) -> None:
    """Check the right and a wrong answer, then solve the artifact statically."""
    with zipfile.ZipFile(jar) as archive:
        for name in archive.namelist():
            if name.endswith(".class") and not name.startswith(RUNTIME_PREFIXES):
                if flag in archive.read(name):
                    raise RuntimeError(f"plaintext flag leaked into {name}")

    if run_verifier(jar, flag) != "correct":
        raise RuntimeError("verifier rejected the correct flag")
    wrong = bytes([flag[0] ^ 1]) + flag[1:]
    if run_verifier(jar, wrong) != "try again":
        raise RuntimeError("verifier accepted a wrong flag")

    from solve import solve_artifact

    recovered = solve_artifact(jar)
    if recovered != flag:
        raise RuntimeError(
            f"static solver recovered {recovered!r}, expected {flag!r}"
        )


def write_player_zip(zip_path: Path, jar_bytes: bytes) -> None:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr(INNER_ARTIFACT, jar_bytes)


def make_instance(flag: bytes | None = None) -> dict:
    """Generate a fresh instance description (flag + cipher material)."""
    from challenge_common import make_flag

    if flag is None:
        flag = make_flag()
    validate_flag(flag)
    seed, constant, key, nonce = new_secrets()
    ciphertext = encrypt_flag(flag, constant, key, nonce)
    return {
        "flag": flag,
        "seed": seed,
        "constant": constant,
        "key": key,
        "nonce": nonce,
        "ciphertext": ciphertext,
        "config_source": render_config_source(
            seed, constant, key, nonce, ciphertext
        ),
    }


def meta_json(instance: dict, extra: dict) -> dict:
    return {
        "flag": instance["flag"].decode("ascii"),
        "cipher": (
            "ChaCha20 (original layout: 64-bit counter, 8-byte nonce; "
            "custom 16-byte constant; 6-round ARX-derived masked arrays)"
        ),
        "chacha_variant": "original",
        "derivation": "6-round ARX (rotations 5/13/17/9), domains 0 and 1",
        "seed_hex": instance["seed"].hex(),
        "constant_hex": instance["constant"].hex(),
        "key_hex": instance["key"].hex(),
        "nonce_hex": instance["nonce"].hex(),
        "counter": 0,
        "ciphertext_hex": instance["ciphertext"].hex(),
        "plaintext_len": len(instance["flag"]),
        **extra,
    }
