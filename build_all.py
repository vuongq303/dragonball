#!/usr/bin/env python3
"""Dispatch platform builds and report incomplete targets."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
HOSTS = {"linux": "linux", "darwin": "macos", "win32": "windows"}
DESKTOP_TARGETS = {"linux": "Linux", "macos": "macOS", "windows": "Windows"}
PLATFORMS = ("android", "ios", "windows", "macos", "linux", "server")
MISSING_TARGETS = {
    "ios": "Requires an in-process iOS Java ME runtime and an Xcode project.",
    "server": "Requires the authoritative game backend and database schema.",
}


def build(target, mode, host, desktop_options):
    if target in MISSING_TARGETS:
        print(f"BLOCKED {target}: {MISSING_TARGETS[target]}", flush=True)
        return False

    if target == "android":
        command = [sys.executable, "platform/android/build.py", "--mode", mode]
    elif target != host:
        print(f"BLOCKED {target}: run this desktop build on {target}.", flush=True)
        return False
    else:
        command = [
            sys.executable, "platform/desktop/build.py", DESKTOP_TARGETS[target],
            mode.capitalize(), *desktop_options,
        ]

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
    java = parser.add_mutually_exclusive_group()
    java.add_argument("--jdk-home", help="Use this Desktop JDK installation")
    java.add_argument("--java-version", type=int, help="Select an installed Desktop Java major version")
    parser.add_argument("--package", choices=("auto", "native", "portable"), default="auto",
                        help="Select the Desktop packaging format")
    args = parser.parse_args()

    host = HOSTS.get(sys.platform)
    requested = args.target or ["desktop"]
    if "desktop" in requested and host is None:
        parser.error(f"No desktop builder for the current host ({sys.platform})")
    expanded = PLATFORMS if "all" in requested else (host if target == "desktop" else target for target in requested)
    targets = tuple(dict.fromkeys(expanded))
    desktop_options = ["--package", args.package]
    if args.jdk_home is not None:
        desktop_options.extend(("--jdk-home", args.jdk_home))
    if args.java_version is not None:
        desktop_options.extend(("--java-version", str(args.java_version)))
    results = [build(target, args.mode, host, desktop_options) for target in targets]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
