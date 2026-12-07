"""Build exact-source replacements for Android dependencies hosted on JitPack."""

from io import BytesIO
from pathlib import Path
import subprocess
from zipfile import ZipFile


PNGJ_COMMIT = "93a07e88e6ea07bd6aee4ef34fa8c17630323ac8"
FILEPICKER_COMMIT = "dc26b8281e2e71019501db85f526daeca09dd80d"


def archive(source: Path, commit: str, *paths: str) -> ZipFile:
    if not source.is_dir():
        raise ValueError(f"Missing dependency checkout: {source}")
    tree = subprocess.check_output(
        ["git", "-C", str(source), "archive", "--format=zip", commit, "--", *paths]
    )
    return ZipFile(BytesIO(tree))


def add_pngj(project: Path, source: Path) -> None:
    module = project / "android-vendor" / "pngj"
    module.mkdir(parents=True)
    with archive(source, PNGJ_COMMIT, "src/main/java", "src/main/resources") as files:
        files.extractall(module)
    resources = module / "src/main/resources"
    notices = resources / "META-INF"
    notices.mkdir()
    for name in ("LICENSE.txt", "NOTICE.txt"):
        (resources / name).rename(notices / f"pngj-{name}")
    (module / "build.gradle").write_text(
        "plugins { id 'java-library' }\n"
        "java {\n"
        "    sourceCompatibility = JavaVersion.VERSION_1_8\n"
        "    targetCompatibility = JavaVersion.VERSION_1_8\n"
        "}\n",
        encoding="utf-8",
    )


def add_filepicker(project: Path, source: Path) -> None:
    module = project / "android-vendor" / "filepicker"
    module.mkdir(parents=True)
    with archive(source, FILEPICKER_COMMIT, "library/src/main", "LICENSE") as files:
        for entry in files.infolist():
            if entry.is_dir():
                continue
            name = entry.filename.removeprefix("library/")
            target = module / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(files.read(entry))
    manifest = module / "src/main/AndroidManifest.xml"
    manifest.write_text(
        manifest.read_text(encoding="utf-8").replace(' package="com.nononsenseapps.filepicker"', ""),
        encoding="utf-8",
    )
    notices = module / "src/main/resources/META-INF"
    notices.mkdir(parents=True, exist_ok=True)
    (module / "LICENSE").rename(notices / "filepicker-LICENSE")
    (module / "build.gradle").write_text(
        "plugins { id 'com.android.library' }\n"
        "android {\n"
        "    namespace 'com.nononsenseapps.filepicker'\n"
        "    compileSdk rootProject.ext.COMPILE_SDK\n"
        "    defaultConfig { minSdk rootProject.ext.MIN_SDK }\n"
        "}\n"
        "dependencies {\n"
        "    implementation 'androidx.legacy:legacy-support-v4:1.0.0'\n"
        "    api 'androidx.appcompat:appcompat:1.7.1'\n"
        "    api 'androidx.recyclerview:recyclerview:1.4.0'\n"
        "}\n",
        encoding="utf-8",
    )


def add_vendors(project: Path, vendor_root: Path) -> None:
    app = project / "app/build.gradle"
    app_contents = app.read_text(encoding="utf-8")
    for artifact, version in (("pngj", "2.2.3"), ("filepicker", "4.3.0")):
        dependency = f"implementation 'com.github.nikita36078:{artifact}:{version}'"
        if app_contents.count(dependency) != 1:
            raise ValueError(f"Pinned dependency declaration changed: {dependency}")
        app_contents = app_contents.replace(dependency, f"implementation project(':{artifact}')")

    add_pngj(project, vendor_root / "pngj")
    add_filepicker(project, vendor_root / "filepicker")
    app.write_text(app_contents, encoding="utf-8")
    settings = project / "settings.gradle"
    settings_content = settings.read_text(encoding="utf-8")
    settings_content = "\n".join(line for line in settings_content.splitlines() if '"https://jitpack.io"' not in line)
    settings.write_text(
        settings_content
        + "\ninclude ':pngj', ':filepicker'\n"
          "project(':pngj').projectDir = file('android-vendor/pngj')\n"
          "project(':filepicker').projectDir = file('android-vendor/filepicker')\n",
        encoding="utf-8",
    )
