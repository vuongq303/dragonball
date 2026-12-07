"""Build native desktop application images from a pinned FreeJ2ME-Plus checkout."""

import argparse
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

from prepare_runtime import prepare_runtime

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = "e1059a9dcfb2af0c520ef26ddbcb9548f4fff4a6"
APP = "DragonBallOnline"
VERSION = "2.0.0"
JAVA_SE_XML = ("src/javax/xml/", "src/org/w3c/dom/", "src/org/xml/sax/")
RUNTIME_XML = ("src/javax/xml/rpc/", "src/org/w3c/dom/svg/")


def run(*command: object, cwd: Path = ROOT) -> None:
    subprocess.run([str(part) for part in command], cwd=cwd, check=True)


def java_program(name: str) -> str:
    home = os.environ.get("JAVA_HOME")
    if home:
        exe = Path(home).resolve() / "bin" / (name + ".exe" if os.name == "nt" else name)
        if exe.is_file():
            return str(exe)
        raise ValueError(f"{exe} is missing")
    exe = shutil.which(name)
    if exe is None:
        raise ValueError(f"{name} unavailable. Set JAVA_HOME to a full JDK 21 installation.")
    return exe


def use_source(path: str) -> bool:
    return path.startswith(RUNTIME_XML) or not path.startswith(JAVA_SE_XML)


def archive_runtime(upstream: Path, stage: Path, input_dir: Path, java: str, mode: str) -> None:
    source_archive = stage / "freej2me-plus-upstream.zip"
    run("git", "-C", upstream, "archive", "--format=zip", f"--output={source_archive}", UPSTREAM)
    source = stage / "source"
    with ZipFile(source_archive) as archive:
        archive.extractall(source)

    prepare_runtime(source / "src")
    launcher = ROOT / "platform/desktop/DesktopLauncher.java"
    shutil.copyfile(launcher, source / launcher.name)
    classes = stage / "classes"
    classes.mkdir()
    sources = sorted(path.relative_to(source).as_posix() for path in (source / "src").rglob("*.java"))
    (source / "sources.txt").write_text(
        "\n".join([path for path in sources if use_source(path)] + [launcher.name]) + "\n",
        encoding="utf-8",
    )
    run(java, "-m", "jdk.compiler/com.sun.tools.javac.Main", "--release", "21",
        "-encoding", "UTF-8", "-g" if mode == "Debug" else "-g:none",
        "-d", classes, "@sources.txt", cwd=source)

    with ZipFile(input_dir / "dragonball-desktop.jar", "w", compression=ZIP_DEFLATED) as jar:
        jar.writestr("META-INF/MANIFEST.MF",
                     "Manifest-Version: 1.0\r\nMain-Class: dev.dragonball.desktop.DesktopLauncher\r\n\r\n")
        for directory in (classes, source / "META-INF", source / "resources"):
            prefix = "META-INF/" if directory.name == "META-INF" else ""
            for path in sorted(directory.rglob("*")):
                if path.is_file():
                    jar.write(path, prefix + path.relative_to(directory).as_posix())

    notices = input_dir / "desktop-source"
    notices.mkdir()
    shutil.copyfile(source / "LICENSE", notices / "LICENSE")
    shutil.copyfile(source_archive, notices / source_archive.name)
    for name in ("DesktopLauncher.java", "prepare_runtime.py", "build.py"):
        shutil.copyfile(ROOT / "platform/desktop" / name, notices / name)
    (notices / "UPSTREAM.txt").write_text(
        f"FreeJ2ME-Plus, TASEmulators/freej2me-plus\nGit commit {UPSTREAM}\n"
        "prepare_runtime.py applies the desktop build modifications to the archived source.\n"
        "DesktopLauncher.java is the entry point. See LICENSE for emulator and ASM notices.\n",
        encoding="utf-8",
    )


def build(target: str, mode: str, upstream: Path, runtime_image: Path | None) -> Path:
    target_os = {"Linux": "Linux", "macOS": "Darwin", "Windows": "Windows"}[target]
    if platform.system() != target_os:
        raise ValueError(f"{target} app-images require a {target} build host")
    java = java_program("java")
    jpackage = java_program("jpackage")
    version = subprocess.check_output([java, "-version"], stderr=subprocess.STDOUT, text=True)
    if 'version "21' not in version:
        raise ValueError("Use JDK 21 for packaging and compiling FreeJ2ME-Plus")
    run(jpackage, "--version")

    output = ROOT / "dist" / target
    if mode == "Debug":
        output /= "Debug"
    output.mkdir(parents=True, exist_ok=True)
    app_name = f"{APP}.app" if target == "macOS" else APP
    image = output / app_name
    marker = output / f".{APP}.managed-image"
    if image.exists() and not marker.is_file():
        raise ValueError(f"Preserving existing output at {image}. Move it before rebuilding.")
    with tempfile.TemporaryDirectory(prefix=".desktop-build-", dir=output) as tmp:
        stage = Path(tmp)
        input_dir = stage / "input"
        input_dir.mkdir()
        print(f"[1/4] Stage shared Java ME client for {target} {mode}", flush=True)
        run(sys.executable, ROOT / "platform/stage_game.py", "--output", input_dir / "dragonball-game.jar")
        print(f"[2/4] Compile FreeJ2ME-Plus and desktop launcher from {UPSTREAM}", flush=True)
        archive_runtime(upstream, stage, input_dir, java, mode)
        print("[3/4] Produce native application image", flush=True)
        jpackage_args = [
            "--type", "app-image", "--name", APP, "--app-version", VERSION,
            "--input", str(input_dir), "--dest", str(stage / "output"),
            "--main-jar", "dragonball-desktop.jar", "--main-class", "dev.dragonball.desktop.DesktopLauncher",
            "--java-options", "-Dfile.encoding=ISO_8859_1",
        ]
        if runtime_image:
            runtime_java = runtime_image / "bin" / ("java.exe" if target == "Windows" else "java")
            if not runtime_java.is_file():
                raise ValueError(f"Runtime image lacks {runtime_java}")
            if target == "Linux" and not (runtime_image / "lib/libawt_xawt.so").is_file():
                raise ValueError("Supplied Linux Java runtime lacks its AWT GUI library")
            jpackage_args.extend(("--runtime-image", str(runtime_image)))
        else:
            jpackage_args.extend((
                "--add-modules", "java.desktop,jdk.management,jdk.charsets,jdk.localedata",
                "--jlink-options", "--strip-debug --no-header-files --no-man-pages",
            ))
        if target == "Linux":
            jpackage_args.extend(("--icon", str(ROOT / "icon.png")))
        if target == "Windows" and mode == "Debug":
            jpackage_args.append("--win-console")
        run(jpackage, *jpackage_args)

        candidate = stage / "output" / app_name
        launcher = {
            "Linux": Path("bin") / APP,
            "macOS": Path("Contents/MacOS") / APP,
            "Windows": Path(f"{APP}.exe"),
        }[target]
        print("[4/4] Validate the native launcher and offline transport policy", flush=True)
        run(candidate / launcher, "--version")
        run(candidate / launcher, "--check-offline")
        old = stage / "previous-image"
        if image.exists():
            image.rename(old)
        try:
            candidate.rename(image)
            marker.touch()
        except OSError:
            if old.exists() and not image.exists():
                old.rename(image)
            raise
    return image / launcher


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=("Linux", "macOS", "Windows"))
    parser.add_argument("mode", nargs="?", default="Release", choices=("Release", "Debug"))
    parser.add_argument("--emulator-source", type=Path, default=os.environ.get("FREEJ2ME_PLUS_SOURCE"))
    parser.add_argument("--runtime-image", type=Path, default=os.environ.get("DESKTOP_RUNTIME_IMAGE"))
    options = parser.parse_args()
    if not options.emulator_source:
        parser.error("Set FREEJ2ME_PLUS_SOURCE to a trusted FreeJ2ME-Plus checkout containing the pinned commit")
    try:
        image = build(options.target, options.mode, options.emulator_source.resolve(),
                      options.runtime_image.resolve() if options.runtime_image else None)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Desktop build failed: {error}", file=sys.stderr)
        return 1
    print(f"Launcher: {image}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
