#!/usr/bin/env python3
"""Dispatch platform builds and report incomplete targets."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
HOSTS = {"linux": "linux", "darwin": "macos", "win32": "windows"}
PLATFORMS = ("android", "ios", "windows", "macos", "linux", "server")
MISSING_TARGETS = {
    "ios": "Requires an in-process iOS Java ME runtime and an Xcode project.",
    "server": "Requires the authoritative game backend and database schema.",
}


def build(target, mode, host):
    if target in MISSING_TARGETS:
        print(f"BLOCKED {target}: {MISSING_TARGETS[target]}", flush=True)
        return False

    if target == "android":
        command = [sys.executable, "platform/android/build.py", "--mode", mode]
    elif target != host:
        print(f"BLOCKED {target}: run this desktop build on {target}.", flush=True)
        return False
    elif target == "windows":
        command = ["cmd.exe", "/d", "/c", "build_windows.bat", mode.capitalize()]
    else:
        command = ["bash", f"build_{target}.sh", mode.capitalize()]

    print(f"Building {target} ({mode})", flush=True)
    try:
        result = subprocess.run(command, cwd=ROOT, check=False)
    except OSError as error:
        print(f"FAIL {target}: {error}", flush=True)
        return False

    if result.returncode:
        print(f"FAIL {target}: builder exited with status {result.returncode}.", flush=True)
        return False
    print(f"PASS {target}: builder completed.", flush=True)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", action="append", choices=("desktop", "all", *PLATFORMS))
    parser.add_argument("--mode", choices=("debug", "release"), default="release")
    args = parser.parse_args()

    host = HOSTS.get(sys.platform)
    requested = args.target or ["desktop"]
    if "desktop" in requested and host is None:
        parser.error(f"No desktop builder for the current host ({sys.platform})")
    expanded = PLATFORMS if "all" in requested else (host if target == "desktop" else target for target in requested)
    targets = tuple(dict.fromkeys(expanded))
    results = [build(target, args.mode, host) for target in targets]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
