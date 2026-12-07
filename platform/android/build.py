#!/usr/bin/env python3
"""Build the offline native Android MIDlet port with the pinned J2ME Loader runtime."""
import argparse
import hashlib
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from xml.etree import ElementTree

from prepare_runtime import APP_ID, prepare_runtime
from vendor import add_vendors

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOADER_COMMIT = "776f13e364380583338ce73af0bc984a7409f676"
SOUND_FONT = Path("app/src/main/cpp/mmapi_tsf/TinySoundFont")
SOUND_FONT_COMMIT = "92a8f0e9fe3c98358be7d8564db21fc4b1142d04"
ASM_SHA512 = (
    "2a1efacc8d283a86fabe2a3cf48559736ec9b7a122fd25b84a2f148aa41ce0a537"
    "256cd4148072e43f4ce9430767849306fada07ae19dc4a247aeb9385b70856"
)
ANDROID_NS = "{http://schemas.android.com/apk/res/android}"
ALLOWED_PERMISSIONS = {APP_ID + suffix + ".DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION"
                       for suffix in ("", ".debug")}


def run(*command, **kwargs):
    return subprocess.run([str(part) for part in command], check=True, **kwargs)


def output(*command):
    return run(*command, stdout=subprocess.PIPE).stdout


def java_tool(name):
    tool = name + (".exe" if os.name == "nt" else "")
    home = os.environ.get("JAVA_HOME")
    result = (Path(home) / "bin" / tool) if home else shutil.which(tool)
    if not result or not Path(result).is_file():
        raise ValueError(f"JDK executable {name} unavailable. Set JAVA_HOME or add the JDK to PATH.")
    return Path(result)


def verified_checkout(folder, commit):
    if not folder.is_dir() or output("git", "-C", folder, "rev-parse", "HEAD").decode().strip() != commit:
        raise ValueError(f"Expected checkout {commit} at {folder}")


def export_checkout(folder, commit, destination, *paths):
    command = ["git", "-C", folder, "archive", "--format=zip", commit]
    if paths:
        command.extend(("--", *paths))
    with zipfile.ZipFile(io.BytesIO(output(*command))) as source:
        source.extractall(destination)


def sdk_platform(sdk):
    for platform in ("android-37", "android-37.0"):
        candidate = sdk / "platforms" / platform / "android.jar"
        if candidate.is_file():
            return candidate
    raise ValueError("Install Android SDK platform 37")


def require_tool(path):
    if not path.is_file():
        raise ValueError(f"Required tool missing: {path}")
    return path


def compile_game(stage, loader, asm, java, resources):
    print("[1/4] Preparing shared Java ME game archive", flush=True)
    game = stage / "dragonball-game.jar"
    run(sys.executable, ROOT / "platform/stage_game.py", "--output", game)
    print("[2/4] Adapting MIDlet classes for Android DEX", flush=True)
    relative_visitors = "dexlib/src/main/java/org/microemu/android/asm"
    converter_source = stage / "converter-source"
    export_checkout(loader, LOADER_COMMIT, converter_source, relative_visitors)
    visitors = converter_source / relative_visitors
    compiler = stage / "converter"
    compiler.mkdir()
    run(java, "-m", "jdk.compiler/com.sun.tools.javac.Main", "-cp", asm, "-d", compiler,
        *sorted(visitors.glob("*.java")), HERE / "PrepareMidlet.java")
    class_jar = stage / "dragonball-classes.jar"
    run(java, "-cp", os.pathsep.join(map(str, (compiler, asm))), "PrepareMidlet", game, class_jar, resources)
    return class_jar


def check_manifests(project, mode):
    candidates = [
        path for path in (project / "app/build/intermediates/merged_manifests").rglob("AndroidManifest.xml")
        if f"midlet{mode.capitalize()}" in path.parts
    ]
    if not candidates:
        raise ValueError("The Android build did not produce a merged MIDlet manifest")
    for path in candidates:
        manifest = ElementTree.parse(path).getroot()
        permissions = {node.get(ANDROID_NS + "name") for node in manifest if node.tag.startswith("uses-permission")}
        if permissions - ALLOWED_PERMISSIONS:
            raise ValueError(f"Unexpected Android permissions: {permissions - ALLOWED_PERMISSIONS}")
        application = manifest.find("application")
        if application is None or application.get(ANDROID_NS + "usesCleartextTraffic") != "false":
            raise ValueError("The merged Android manifest did not retain the offline policy")


def find_artifact(output_dir, extension):
    matches = list(output_dir.rglob("*" + extension))
    if len(matches) != 1:
        raise ValueError(f"Expected one {extension} in {output_dir}. Found {len(matches)}")
    return matches[0]


def verify_artifacts(project, args):
    check_manifests(project, args.mode)
    apk = find_artifact(project / "app/build/outputs/apk/midlet" / args.mode, ".apk")
    aab = find_artifact(project / "app/build/outputs/bundle" / f"midlet{args.mode.capitalize()}", ".aab")
    aapt = require_tool(args.sdk / "build-tools/37.0.0" / ("aapt2.exe" if os.name == "nt" else "aapt2"))
    permissions = set(re.findall(r"uses-permission: name='([^']+)'", output(aapt, "dump", "permissions", apk).decode()))
    if permissions - ALLOWED_PERMISSIONS:
        raise ValueError(f"Unexpected permissions in the APK: {permissions - ALLOWED_PERMISSIONS}")
    for path, entry in ((apk, "classes.dex"), (aab, "base/dex/classes.dex")):
        with zipfile.ZipFile(path) as archive:
            if archive.testzip():
                raise ValueError(f"Corrupt Android output: {path.name}")
            with archive.open(entry) as dex:
                if dex.read(4) != b"dex\n":
                    raise ValueError(f"Invalid DEX payload: {path.name}")
    return apk, aab


def build(args):
    java = java_tool("java")
    if hashlib.sha512(args.asm.read_bytes()).hexdigest() != ASM_SHA512:
        raise ValueError("Expected the verified ASM 9.11 JAR")
    verified_checkout(args.loader_source, LOADER_COMMIT)
    platform = sdk_platform(args.sdk)
    tmp_parent = args.build_dir.resolve() if args.build_dir else None
    if tmp_parent:
        tmp_parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="dragonball-android-", dir=tmp_parent) as work:
        stage = Path(work)
        if args.prepare_only:
            resources = stage / "resources"
            classes = compile_game(stage, args.loader_source, args.asm, java, resources)
            d8 = require_tool(args.sdk / "build-tools/37.0.0" / ("d8.bat" if os.name == "nt" else "d8"))
            dex = stage / "dex"
            dex.mkdir()
            run(d8, "--min-api", "21", "--lib", platform, "--output", dex, classes)
            dex_file = dex / "classes.dex"
            with dex_file.open("rb") as data:
                if dex_file.stat().st_size <= 8 or data.read(4) != b"dex\n":
                    raise ValueError("D8 did not write a valid DEX payload")
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("xb") as target, dex_file.open("rb") as source:
                shutil.copyfileobj(source, target)
            print(f"Client-only DEX, without runtime: {args.output}", flush=True)
            return

        submodule = args.loader_source / SOUND_FONT
        verified_checkout(submodule, SOUND_FONT_COMMIT)
        project = stage / "runtime"
        export_checkout(args.loader_source, LOADER_COMMIT, project)
        export_checkout(submodule, SOUND_FONT_COMMIT, project / SOUND_FONT)
        project_app = project / "app/src/midlet"
        # Replace the pinned upstream proof-of-concept MIDlet with the actual game.
        (project_app / "java/com/example/porting/HelloMidlet.java").unlink()
        (project_app / "resources/MIDLET-META-INF/MANIFEST.MF").unlink()
        (project_app / "resources/com/example/porting/sample.ext").unlink()
        classes = compile_game(stage, args.loader_source, args.asm, java, project_app / "resources")
        imported = project / "app/libs"
        imported.mkdir(exist_ok=True)
        shutil.copyfile(classes, imported / classes.name)
        with (project / "app/build.gradle").open("a", encoding="utf-8") as script:
            script.write(f"\ndependencies {{ midletImplementation files('libs/{classes.name}') }}\n")
        prepare_runtime(project)
        add_vendors(project, args.vendor_sources)
        # The staged source is a Git archive and the unused development flavor counts Git history.
        gradle_file = project / "app/build.gradle"
        script = gradle_file.read_text(encoding="utf-8")
        script = script.replace('def result = "git rev-list HEAD --count".execute().text.trim()\n    return result.toInteger()', "return 103")
        gradle_file.write_text(script, encoding="utf-8")
        if args.signing_properties:
            shutil.copyfile(args.signing_properties, project / "keystore.properties")

        env = os.environ.copy()
        env.update(ANDROID_HOME=str(args.sdk), ANDROID_SDK_ROOT=str(args.sdk))
        default_android_home = stage / "android-home"
        env.setdefault("ANDROID_USER_HOME", str(default_android_home))
        Path(env["ANDROID_USER_HOME"]).mkdir(parents=True, exist_ok=True)
        variant = "Midlet" + args.mode.capitalize()
        print(f"[3/4] Building signed debug or configured release APK/AAB ({variant})", flush=True)
        run(args.gradle, "--no-daemon", "--console=plain", f":app:assemble{variant}",
            f":app:bundle{variant}", cwd=project, env=env)
        print("[4/4] Verifying Android binaries and permissions", flush=True)
        apk, aab = verify_artifacts(project, args)
        args.output.mkdir(parents=True, exist_ok=True)
        for path, suffix in ((apk, ".apk"), (aab, ".aab")):
            target = args.output / ("DragonBallOnline" + suffix)
            shutil.copyfile(path, target)
            print(target, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--loader-source", type=Path, default=os.environ.get("J2ME_LOADER_SOURCE"))
    parser.add_argument("--vendor-sources", type=Path, default=os.environ.get("ANDROID_VENDOR_SOURCES"))
    parser.add_argument("--asm", type=Path, default=os.environ.get("ANDROID_ASM_JAR"))
    parser.add_argument("--sdk", type=Path, default=os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT"))
    parser.add_argument("--gradle", default=os.environ.get("ANDROID_GRADLE") or shutil.which("gradle"))
    parser.add_argument("build_mode", nargs="?", type=str.lower, choices=("debug", "release"))
    parser.add_argument("--mode", type=str.lower, choices=("debug", "release"))
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--build-dir", type=Path, help="Directory in which to create the temporary staged project")
    parser.add_argument("--signing-properties", type=Path, default=os.environ.get("ANDROID_SIGNING_PROPERTIES"), help="External release signing properties with absolute storeFile")
    args = parser.parse_args()
    args.mode = args.mode or args.build_mode or "debug"

    for key in ("loader_source", "asm", "sdk"):
        path = getattr(args, key)
        if path is None:
            parser.error(f"--{key.replace('_', '-')} is required")
        setattr(args, key, path.resolve())
    if args.prepare_only and args.output is None:
        parser.error("--prepare-only needs --output PATH.dex")
    if not args.prepare_only:
        if args.vendor_sources is None or not args.gradle:
            parser.error("Full builds require --vendor-sources and --gradle (Gradle 9.6)")
        args.vendor_sources = args.vendor_sources.resolve()
        args.gradle = shutil.which(args.gradle) or str(Path(args.gradle).resolve())
        if args.mode == "release" and args.signing_properties is None:
            parser.error("Release requires --signing-properties outside the repository")
    if args.output is None:
        args.output = ROOT / "dist/Android"
        if args.mode == "debug":
            args.output /= "Debug"
    args.output = args.output.resolve()

    try:
        build(args)
    except (OSError, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        print(f"Android build failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
