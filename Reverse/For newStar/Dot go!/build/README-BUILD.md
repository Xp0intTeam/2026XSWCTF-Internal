# Dot Go! CTF — build notes

This tree is the challenge source. It intentionally does **not** include keys,
the flag, generated native headers, build outputs, or test reports.

## Requirements

- Godot 4.5.1 (matching the exported templates)
- godot-cpp 4.5
- Android SDK, NDK, JDK 21, SCons
- A custom Godot Android template zip built with the same PCK key
  (`android_source.zip`)

## Environment

```text
GODOT_CPP_PATH       path to godot-cpp 4.5
GODOT_BIN            path to the Godot 4.5.1 executable
GODOT_SRC            path to the Godot 4.5.1 source tree
ANDROID_HOME         Android SDK path (or ANDROID_SDK_ROOT)
JAVA_HOME            JDK path
GODOT_TEMPLATE_ZIP   path to android_source.zip built with the PCK key
PCK_KEY_FILE         PCK key file (64 hex characters)
RELEASE_KEYSTORE     release keystore
RELEASE_PASS_FILE    file containing the keystore password
```

## Build order

1. Generate the local export preset from the sanitized example:

```bash
python tools/configure_export.py
```

2. Generate the flag and AES data. Without `--flag`, a new random flag is
   generated; use `--flag 'flag{...}'` to reproduce a specific one:

```bash
python tools/gen_flag.py
```

3. Compile and encrypt the flag-check payload for both Android ABIs:

```bash
python tools/build_payload.py
```

4. Generate the encrypted native string blob (method/argument names):

```bash
python tools/gen_strings.py
```

5. Compile the GDExtension:

```bash
cd addons/challenge_native
export GODOT_CPP_PATH=/path/to/godot-cpp
export ANDROID_HOME=/path/to/android-sdk
scons platform=android target=template_release arch=arm64 -j24
scons platform=android target=template_release arch=x86_64 -j24
```

6. Export the signed APK:

```bash
cd ../..
export GODOT_BIN=/path/to/godot
export PCK_KEY_FILE=/path/to/pck.key
export RELEASE_KEYSTORE=/path/to/release.keystore
export RELEASE_PASS_FILE=/path/to/release.pass
bash tools/export_android_release.sh build/DotGoCTF-release.apk
```

7. Static checks:

```bash
python -I tools/verify_encrypted_apk.py build/DotGoCTF-release.apk
python -I tools/verify_protected_so.py build/DotGoCTF-release.apk
```

## Windows debug build (optional)

Add the Windows library line to `addons/challenge_native/challenge.gdextension`
locally:

```ini
windows.debug.x86_64 = "res://addons/challenge_native/bin/x86_64/libchallenge.dll"
```

Then:

```bash
cd addons/challenge_native
export GODOT_CPP_PATH=/path/to/godot-cpp
scons platform=windows target=template_debug arch=x86_64 -j24
```
