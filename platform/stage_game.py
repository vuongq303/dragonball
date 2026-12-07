#!/usr/bin/env python3
"""Package the committed Java ME client shared by platform launchers."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
GAME_PATHS = (
    "META-INF/MANIFEST.MF", "README.md", "icon.png", "img_by_name",
    "main", "map", "multiscale-optional.txt", "music", "myfont", "mymap",
    "sound", "update_data", "x", "x1", "x3",
)
EXPECTED_MANIFEST = {
    "MIDlet-1": "DragonBoy,/icon.png,main.GameMidlet",
    "MicroEdition-Configuration": "CLDC-1.1",
    "MicroEdition-Profile": "MIDP-2.0",
}


def verify_archive(archive):
    with ZipFile(archive) as game:
        bad_member = game.testzip()
        if bad_member is not None:
            raise ValueError(f"CRC check failed for {bad_member}")

        manifest = game.read("META-INF/MANIFEST.MF").decode("utf-8")
        fields = dict(line.split(": ", 1) for line in manifest.splitlines() if ": " in line)
        for name, expected in EXPECTED_MANIFEST.items():
            if fields.get(name) != expected:
                raise ValueError(f"Invalid manifest field: {name}")

        if not game.read("main/GameMidlet.class").startswith(b"\xca\xfe\xba\xbe"):
            raise ValueError("Missing Java ME entrypoint bytecode")
        if not game.read("icon.png").startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("Invalid client icon")
        return sum(not entry.is_dir() for entry in game.infolist())


def stage(output, revision):
    git = ["git", "-C", str(ROOT)]
    commit = subprocess.check_output(
        [*git, "rev-parse", "--verify", "--end-of-options", revision + "^{commit}"], text=True
    ).strip()
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".jar", dir=output.parent, delete=False) as file:
        staged = Path(file.name)
    try:
        subprocess.run(
            [*git, "archive", "--format=zip", f"--output={staged}", commit, "--", *GAME_PATHS],
            check=True,
        )
        count = verify_archive(staged)
        with staged.open("rb") as archive:
            digest = hashlib.sha256()
            for chunk in iter(lambda: archive.read(1024 * 1024), b""):
                digest.update(chunk)
        os.replace(staged, output)
    finally:
        if staged.exists():
            staged.unlink()
    print(f"Java ME client: {output}")
    print(f"Commit: {commit} | Files: {count} | SHA-256: {digest.hexdigest()}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="Destination JAR")
    parser.add_argument("--revision", default="HEAD", help="Committed game revision (default: HEAD)")
    args = parser.parse_args()
    stage(args.output, args.revision)


if __name__ == "__main__":
    main()
