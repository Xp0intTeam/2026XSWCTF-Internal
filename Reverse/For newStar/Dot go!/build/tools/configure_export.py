#!/usr/bin/env python3
"""Create the local export_presets.cfg from the sanitized example.

Set GODOT_TEMPLATE_ZIP to the android_source.zip built with the PCK key,
or pass it as the first argument.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLACEHOLDER = "__ANDROID_SOURCE_TEMPLATE__"


def main() -> int:
    template = os.environ.get("GODOT_TEMPLATE_ZIP") or (sys.argv[1] if len(sys.argv) > 1 else "")
    if not template:
        print("Set GODOT_TEMPLATE_ZIP or pass the template zip path", file=sys.stderr)
        return 2
    template = template.replace("\\", "/")
    example = ROOT / "export_presets.cfg.example"
    if not example.is_file():
        print(f"missing {example}", file=sys.stderr)
        return 2
    text = example.read_text(encoding="utf-8").replace(PLACEHOLDER, template)
    (ROOT / "export_presets.cfg").write_text(text, encoding="utf-8")
    print("wrote export_presets.cfg")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
