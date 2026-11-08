#!/usr/bin/env python3
"""Static checks for the protected GDExtension libraries.

Verifies that:
  - the ELF symbol/debug tables are stripped;
  - only the GDExtension entry point is exported;
  - method names and build paths do not appear as plain strings;
  - both Android ABIs are present in the APK.
"""
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

BLACKLIST = [
    "202" + "97",
    "C:" + "/Users",
    "C:" + "\\Users",
    "E:" + "/Tools",
    "E:" + "\\Tools",
    "challenges" + "/xsw",
    "flag{",
]


def find_tool(name: str) -> str:
    home = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    if not home:
        raise SystemExit("ANDROID_HOME or ANDROID_SDK_ROOT is required")
    ndk_root = Path(home) / "ndk"
    versions = sorted([p for p in ndk_root.iterdir() if p.is_dir()]) if ndk_root.is_dir() else []
    if not versions:
        raise SystemExit(f"no NDK under {ndk_root}")
    return str(versions[-1] / "toolchains/llvm/prebuilt/windows-x86_64/bin" / f"{name}.exe")


def check_so(path: Path, readelf: str, strings: str) -> list[str]:
    failures = []
    sections = subprocess.run([readelf, "-S", str(path)], capture_output=True, text=True).stdout
    if ".symtab" in sections:
        failures.append(f"{path.name}: .symtab present")
    if ".debug" in sections:
        failures.append(f"{path.name}: debug sections present")

    dyn = subprocess.run([readelf, "--dyn-syms", str(path)], capture_output=True, text=True).stdout
    exported = [line for line in dyn.splitlines() if "challenge_library_init" in line]
    if not exported:
        failures.append(f"{path.name}: challenge_library_init not exported")
    for line in dyn.splitlines():
        if (
            " FUNC " in line
            and "GLOBAL" in line
            and " UND " not in line
            and "challenge_library_init" not in line
        ):
            failures.append(f"{path.name}: unexpected exported function: {line.strip()}")

    text = subprocess.run([strings, "-n", "4", str(path)], capture_output=True, text=True).stdout
    for word in BLACKLIST:
        if word in text:
            failures.append(f"{path.name}: plain string {word!r} present")
    return failures


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: verify_protected_so.py <apk>", file=sys.stderr)
        return 2
    apk = Path(sys.argv[1])
    readelf = find_tool("llvm-readelf")
    strings = find_tool("llvm-strings")

    failures = []
    with zipfile.ZipFile(apk) as z:
        libs = [n for n in z.namelist() if n.endswith("/libchallenge.so")]
        print("libraries:", libs)
        for abi in ("arm64-v8a", "x86_64"):
            if not any(f"lib/{abi}/" in n for n in libs):
                failures.append(f"missing {abi} library")
        with tempfile.TemporaryDirectory() as tmp:
            for name in libs:
                path = Path(tmp) / name.replace("/", "_")
                path.write_bytes(z.read(name))
                failures.extend(check_so(path, readelf, strings))

    if failures:
        print("PROTECTED_SO: FAIL")
        for f in failures:
            print("  -", f)
        return 1
    print("PROTECTED_SO: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
