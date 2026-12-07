"""Build native desktop application images from a pinned FreeJ2ME-Plus checkout."""

import argparse
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

from java_tools import AWT_LIBRARIES, JAVA_OPTIONS, MINIMUM_JAVA, discover_jdks
from prepare_runtime import prepare_runtime

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = "e1059a9dcfb2af0c520ef26ddbcb9548f4fff4a6"
UPSTREAM_URL = "https://github.com/TASEmulators/freej2me-plus.git"
APP = "DragonBallOnline"
VERSION = "2.0.0"
JAVA_SE_XML = ("src/javax/xml/", "src/org/w3c/dom/", "src/org/xml/sax/")
RUNTIME_XML = ("src/javax/xml/rpc/", "src/org/w3c/dom/svg/")
RUNTIME_MODULES = ("java.desktop", "jdk.management", "jdk.charsets", "jdk.localedata")
MAIN_CLASS = "dev.dragonball.desktop.DesktopLauncher"
LAUNCHER_JAR = "dragonball-desktop.jar"


def run(*command: object, cwd: Path = ROOT) -> None:
    subprocess.run([str(part) for part in command], cwd=cwd, check=True)


def has_upstream_commit(source: Path) -> bool:
    if not source.is_dir():
        return False
    result = subprocess.run(
        ["git", "-C", str(source), "rev-parse", "--verify", f"{UPSTREAM}^{{commit}}"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, check=False,
    )
    return result.returncode == 0 and result.stdout.strip() == UPSTREAM


def emulator_source(configured: Path | None) -> Path:
    if configured is not None:
        source = configured.expanduser().resolve()
        if not has_upstream_commit(source):
            raise ValueError(f"FreeJ2ME-Plus checkout {source} does not contain {UPSTREAM}")
        return source

    cache = ROOT / "dist" / ".desktop-dependencies"
    source = cache / UPSTREAM
    if has_upstream_commit(source):
        return source
    if source.exists():
        raise ValueError(f"The FreeJ2ME-Plus cache at {source} is invalid. Move it or use --emulator-source.")

    cache.mkdir(parents=True, exist_ok=True)
    print(f"Fetching pinned FreeJ2ME-Plus source {UPSTREAM} from {UPSTREAM_URL}", flush=True)
    with tempfile.TemporaryDirectory(prefix=".fetch-", dir=cache) as tmp:
        repository = Path(tmp) / "freej2me-plus"
        run("git", "init", "--quiet", repository)
        try:
            run("git", "-C", repository, "fetch", "--depth=1", UPSTREAM_URL, f"{UPSTREAM}:refs/heads/pinned")
        except subprocess.CalledProcessError as error:
            raise ValueError("Could not fetch FreeJ2ME-Plus. Supply a local checkout with --emulator-source.") from error
        if not has_upstream_commit(repository):
            raise ValueError(f"Fetched source does not contain {UPSTREAM}")
        try:
            repository.rename(source)
        except OSError:
            if not has_upstream_commit(source):
                raise
    return source


def use_source(path: str) -> bool:
    return path.startswith(RUNTIME_XML) or not path.startswith(JAVA_SE_XML)


def archive_runtime(upstream: Path, stage: Path, input_dir: Path, jdk, mode: str) -> None:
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
    run(*jdk.compiler, "--release", MINIMUM_JAVA,
        "-encoding", "UTF-8", "-g" if mode == "Debug" else "-g:none",
        "-d", classes, "@sources.txt", cwd=source)

    archive_path = input_dir / LAUNCHER_JAR
    if jdk.jar:
        run(jdk.jar, "--create", "--file", archive_path, "--main-class", MAIN_CLASS,
            "-C", classes, ".", "-C", source, "META-INF", "-C", source / "resources", ".")
    else:
        with ZipFile(archive_path, "w", compression=ZIP_DEFLATED) as jar:
            jar.writestr("META-INF/MANIFEST.MF",
                         f"Manifest-Version: 1.0\r\nMain-Class: {MAIN_CLASS}\r\n\r\n")
            for directory in (classes, source / "META-INF", source / "resources"):
                prefix = "META-INF/" if directory.name == "META-INF" else ""
                for path in sorted(directory.rglob("*")):
                    if path.is_file():
                        jar.write(path, prefix + path.relative_to(directory).as_posix())

    notices = input_dir / "desktop-source"
    notices.mkdir()
    shutil.copyfile(source / "LICENSE", notices / "LICENSE")
    shutil.copyfile(source_archive, notices / source_archive.name)
    for name in ("DesktopLauncher.java", "prepare_runtime.py", "build.py", "java_tools.py"):
        shutil.copyfile(ROOT / "platform/desktop" / name, notices / name)
    (notices / "UPSTREAM.txt").write_text(
        f"FreeJ2ME-Plus, TASEmulators/freej2me-plus\nGit commit {UPSTREAM}\n"
        "prepare_runtime.py applies the desktop build modifications to the archived source.\n"
        "DesktopLauncher.java is the entry point. See LICENSE for emulator and ASM notices.\n",
        encoding="utf-8",
    )


def select_jdk(jdk_home, java_version, package_format, runtime_image):
    portable = None
    for jdk in discover_jdks(jdk_home, java_version):
        if not jdk.has_gui and runtime_image is None:
            print(f"  Skipping {jdk.home}: no desktop AWT library.", flush=True)
            continue
        if package_format == "portable" or jdk.jpackage is not None:
            return jdk
        if portable is None:
            portable = jdk
    if portable is not None and package_format == "auto":
        return portable
    if portable is not None:
        raise ValueError("No compatible JDK provides jpackage. Use --package portable or --package auto.")
    raise ValueError("No compatible desktop JDK found. Use --jdk-home to select a full JDK.")


def check_runtime(runtime: Path, target: str) -> None:
    java = runtime / "bin" / ("java.exe" if target == "Windows" else "java")
    awt = AWT_LIBRARIES["Darwin" if target == "macOS" else target]
    if not java.is_file() or not (runtime / awt).is_file():
        raise ValueError(f"Runtime must contain java and its desktop AWT library: {runtime}")
    version = subprocess.run([java, "-XshowSettings:properties", "-version"],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, check=True).stdout
    specification = re.search(r"^\s*java.specification.version\s*=\s*(\d+)\s*$",
                              version, re.MULTILINE)
    if specification is None or int(specification[1]) < MINIMUM_JAVA:
        raise ValueError(f"Runtime must support Java {MINIMUM_JAVA} bytecode: {runtime}")
    modules = subprocess.check_output([java, "--list-modules"], text=True)
    available = {name.split("@", 1)[0] for name in modules.splitlines()}
    missing = set(RUNTIME_MODULES) - available
    if missing:
        raise ValueError(f"Missing runtime modules in {runtime}: {', '.join(sorted(missing))}")


def check_bundled_runtime(runtime: Path, target: str) -> None:
    root = runtime.resolve()
    for path in runtime.rglob("*"):
        if path.is_symlink() and (path.readlink().is_absolute() or not path.resolve().is_relative_to(root)):
            raise ValueError(f"Runtime link would still depend on the build host: {path}")
    check_runtime(runtime, target)


def create_runtime(jdk, stage: Path, target: str) -> Path:
    if jdk.jlink is not None:
        runtime = stage / "java-runtime"
        try:
            run(jdk.jlink, "--add-modules", ",".join(RUNTIME_MODULES),
                "--strip-debug", "--no-header-files", "--no-man-pages", "--output", runtime)
            check_runtime(runtime, target)
            return runtime
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            print(f"  Could not link a smaller runtime ({error}). Using the selected JDK image.", flush=True)
    check_runtime(jdk.home, target)
    return jdk.home


def native_image(jdk, stage: Path, input_dir: Path, runtime: Path, target: str, mode: str):
    args = [
        "--type", "app-image", "--name", APP, "--app-version", VERSION,
        "--input", input_dir, "--dest", stage / "output", "--main-jar", LAUNCHER_JAR,
        "--main-class", MAIN_CLASS, "--runtime-image", runtime,
    ]
    for option in JAVA_OPTIONS:
        args.extend(("--java-options", option))
    if target == "Linux":
        args.extend(("--icon", ROOT / "icon.png"))
    if target == "Windows" and mode == "Debug":
        args.append("--win-console")
    run(jdk.jpackage, *args)
    launcher = {
        "Linux": Path("bin") / APP,
        "macOS": Path("Contents/MacOS") / APP,
        "Windows": Path(f"{APP}.exe"),
    }[target]
    candidate = stage / "output" / (f"{APP}.app" if target == "macOS" else APP)
    bundled = {
        "Linux": Path("lib/runtime"),
        "macOS": Path("Contents/runtime/Contents/Home"),
        "Windows": Path("runtime"),
    }[target]
    check_bundled_runtime(candidate / bundled, target)
    return candidate, launcher


def portable_image(stage: Path, input_dir: Path, runtime: Path, target: str):
    candidate = stage / f"{APP}-portable"
    candidate.mkdir()
    input_dir.rename(candidate / "app")
    bundled = candidate / "runtime"
    if runtime == stage / "java-runtime":
        runtime.rename(bundled)
    else:
        shutil.copytree(runtime, bundled, symlinks=True)
    check_bundled_runtime(bundled, target)
    if target == "Windows":
        launcher = Path(f"{APP}.bat")
        (candidate / launcher).write_bytes(
            f'@echo off\r\nsetlocal\r\n"%~dp0runtime\\bin\\java.exe" {" ".join(JAVA_OPTIONS)} '
            f'-jar "%~dp0app\\{LAUNCHER_JAR}" %*\r\nexit /b %errorlevel%\r\n'.encode("ascii")
        )
    else:
        launcher = Path(f"{APP}.sh")
        script = candidate / launcher
        script.write_text(
            '#!/bin/sh\nset -eu\n'
            'case "$0" in */*) directory=${0%/*} ;; *) directory=. ;; esac\n'
            'root=$(CDPATH= cd -- "${directory:-/}" && pwd)\n'
            f'exec "$root/runtime/bin/java" {" ".join(JAVA_OPTIONS)} -jar "$root/app/{LAUNCHER_JAR}" "$@"\n',
            encoding="utf-8",
        )
        script.chmod(0o755)
    return candidate, launcher


def verify_launcher(candidate: Path, launcher: Path) -> None:
    print("[4/4] Validate the launcher and offline transport policy", flush=True)
    command = ["cmd.exe", "/d", "/c", launcher.name] if launcher.suffix == ".bat" else [candidate / launcher]
    run(*command, "--version", cwd=candidate)
    run(*command, "--check-offline", cwd=candidate)


def publish(candidate: Path, launcher: Path, output: Path, stage: Path) -> Path:
    image = output / candidate.name
    marker = output / f".{candidate.name.removesuffix('.app')}.managed-image"
    if image.exists() and not marker.is_file():
        raise ValueError(f"Preserving existing output at {image}. Move it before rebuilding.")
    old = stage / "previous-image"
    if image.exists():
        image.rename(old)
    try:
        candidate.rename(image)
        marker.touch()
    except OSError:
        if not image.exists() and old.exists():
            old.rename(image)
        raise
    return image / launcher


def build(target: str, mode: str, upstream: Path | None, runtime_image: Path | None, *,
          jdk_home=None, java_version=None, package_format="auto", output_dir=None) -> Path:
    target_os = {"Linux": "Linux", "macOS": "Darwin", "Windows": "Windows"}[target]
    if platform.system() != target_os:
        raise ValueError(f"{target} app-images require a {target} build host")
    if runtime_image is not None:
        check_runtime(runtime_image, target)
    jdk = select_jdk(jdk_home, java_version, package_format, runtime_image)
    print(f"Selected JDK: {jdk.home} (Java {jdk.major}; targeting Java {MINIMUM_JAVA})", flush=True)
    upstream = emulator_source(upstream)

    output = output_dir.resolve() if output_dir else ROOT / "dist" / target
    if mode == "Debug" and output_dir is None:
        output /= "Debug"
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".desktop-build-", dir=output) as tmp:
        stage = Path(tmp)
        input_dir = stage / "input"
        input_dir.mkdir()
        print(f"[1/4] Stage shared Java ME client for {target} {mode}", flush=True)
        run(sys.executable, ROOT / "platform/stage_game.py", "--output", input_dir / "dragonball-game.jar")
        print(f"[2/4] Compile FreeJ2ME-Plus and desktop launcher from {UPSTREAM}", flush=True)
        archive_runtime(upstream, stage, input_dir, jdk, mode)
        print("[3/4] Prepare the bundled runtime", flush=True)
        runtime = runtime_image if runtime_image is not None else create_runtime(jdk, stage, target)
        if package_format != "portable" and jdk.jpackage is not None:
            print("  Packaging native launcher with jpackage", flush=True)
            candidate, launcher = native_image(jdk, stage, input_dir, runtime, target, mode)
        else:
            print("  Packaging a JAR and startup script with the bundled runtime", flush=True)
            candidate, launcher = portable_image(stage, input_dir, runtime, target)
        verify_launcher(candidate, launcher)
        return publish(candidate, launcher, output, stage)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=("Linux", "macOS", "Windows"))
    parser.add_argument("mode", nargs="?", default="Release", choices=("Release", "Debug"))
    parser.add_argument("--emulator-source", type=Path, default=os.environ.get("FREEJ2ME_PLUS_SOURCE"))
    parser.add_argument("--runtime-image", type=Path, default=os.environ.get("DESKTOP_RUNTIME_IMAGE"))
    jdk = parser.add_mutually_exclusive_group()
    jdk.add_argument("--jdk-home", type=Path, help="Use this JDK installation")
    jdk.add_argument("--java-version", type=int, help="Select the major version of an installed JDK")
    parser.add_argument("--package", choices=("auto", "native", "portable"), default="auto",
                        help="Use jpackage when available, or create a runnable JAR distribution")
    parser.add_argument("--output-dir", type=Path, help="Override the platform output directory")
    options = parser.parse_args()
    try:
        image = build(options.target, options.mode, options.emulator_source,
                      options.runtime_image.resolve() if options.runtime_image else None,
                      jdk_home=options.jdk_home, java_version=options.java_version,
                      package_format=options.package, output_dir=options.output_dir)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Desktop build failed: {error}", file=sys.stderr)
        return 1
    print(f"Launcher: {image}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
