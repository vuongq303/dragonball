"""Find a local JDK and verify that its own tools can build the desktop launcher."""

from collections.abc import Iterator
from dataclasses import dataclass
import locale
import os
from pathlib import Path
import platform
import plistlib
import re
import subprocess
import tempfile

MINIMUM_JAVA = 17
PROBE_TIMEOUT = 20
JAVA_OPTIONS = ("-Dfile.encoding=ISO_8859_1",)
AWT_LIBRARIES = {
    "Linux": "lib/libawt_xawt.so",
    "Darwin": "lib/libawt_lwawt.dylib",
    "Windows": "bin/awt.dll",
}
REGISTRY_ROOTS = (
    r"SOFTWARE\JavaSoft\JDK",
    r"SOFTWARE\JavaSoft\Java Development Kit",
    r"SOFTWARE\Eclipse Adoptium\JDK",
    r"SOFTWARE\AdoptOpenJDK\JDK",
    r"SOFTWARE\Microsoft\JDK",
    r"SOFTWARE\Amazon Corretto",
    r"SOFTWARE\Azul Systems\Zulu",
    r"SOFTWARE\Azul Systems\Zulu JDK",
    r"SOFTWARE\Zulu",
    r"SOFTWARE\OpenJDK",
)
VENDORS = (
    "Java", "Oracle", "Eclipse Adoptium", "AdoptOpenJDK", "Microsoft",
    "Amazon Corretto", "Azul Systems", "Azul", "Zulu", "OpenJDK",
)
PROBE_SOURCE = """public class DesktopBuildProbe {
    public static void main(String[] args) {
        if (!java.nio.charset.StandardCharsets.ISO_8859_1.equals(java.nio.charset.Charset.defaultCharset())) {
            throw new IllegalStateException("The Java ME adapter requires ISO-8859-1 as the default charset.");
        }
        var image = new java.awt.image.BufferedImage(1, 1, java.awt.image.BufferedImage.TYPE_INT_RGB);
        image.createGraphics().dispose();
        System.out.println("desktop-build-probe-ok");
    }
}
"""


@dataclass(frozen=True)
class Jdk:
    home: Path
    major: int
    java: Path
    compiler: tuple[Path | str, ...]
    jar: Path | None
    jlink: Path | None
    jpackage: Path | None
    java_version: str
    javac_version: str
    jpackage_version: str | None
    has_gui: bool
    source: str


def executable_name(name: str) -> str:
    return name + (".exe" if os.name == "nt" else "")


def java_in(home: Path) -> Path:
    return home / "bin" / executable_name("java")


def java_home_layout(path: Path) -> Path:
    bundle_home = path / "Contents" / "Home"
    return bundle_home if java_in(bundle_home).is_file() else path


def jdk_homes(directory: Path, depth: int) -> Iterator[Path]:
    home = java_home_layout(directory)
    if java_in(home).is_file():
        yield home
        return
    if not depth or not directory.is_dir():
        return
    try:
        children = sorted(directory.iterdir())
    except OSError:
        return
    for child in children:
        if child.is_dir():
            yield from jdk_homes(child, depth - 1)


def registry_homes() -> Iterator[Path]:
    import winreg

    def read_tree(hive, key_name: str, view: int, depth: int) -> Iterator[Path]:
        try:
            key = winreg.OpenKey(hive, key_name, 0, winreg.KEY_READ | view)
        except OSError:
            return
        with key:
            for value_name in ("JavaHome", "InstallationPath", "InstallPath", "Path"):
                try:
                    value, kind = winreg.QueryValueEx(key, value_name)
                except OSError:
                    continue
                if kind in (winreg.REG_SZ, winreg.REG_EXPAND_SZ) and value:
                    yield Path(os.path.expandvars(value.strip().strip('"')))
            if depth:
                try:
                    children = [winreg.EnumKey(key, i) for i in range(winreg.QueryInfoKey(key)[0])]
                except OSError:
                    children = []
                for child in children:
                    yield from read_tree(hive, key_name + "\\" + child, view, depth - 1)

    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            for key_name in REGISTRY_ROOTS:
                yield from read_tree(hive, key_name, view, 4)


def mac_java_homes() -> Iterator[Path]:
    try:
        result = subprocess.run(
            ["/usr/libexec/java_home", "-X"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            check=True, timeout=PROBE_TIMEOUT,
        )
        entries = plistlib.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError, plistlib.InvalidFileException):
        return
    if isinstance(entries, list):
        for entry in entries:
            if isinstance(entry, dict) and isinstance(entry.get("JVMHomePath"), str):
                yield Path(entry["JVMHomePath"])


def standard_homes() -> Iterator[Path]:
    host = platform.system()
    home = Path.home()
    if host == "Windows":
        roots = set()
        for variable in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432"):
            if os.environ.get(variable):
                roots.add(Path(os.environ[variable]))
        if os.environ.get("LOCALAPPDATA"):
            local = Path(os.environ["LOCALAPPDATA"])
            roots.add(local / "Programs")
            winget = local / "Microsoft" / "WinGet" / "Packages"
            for pattern in ("*Temurin*", "*OpenJDK*", "*Corretto*", "*Zulu*", "*JDK*"):
                for package in sorted(winget.glob(pattern)):
                    yield from jdk_homes(package, 2)
        for root in sorted(roots):
            for vendor in VENDORS:
                yield from jdk_homes(root / vendor, 2)
    else:
        if host == "Darwin":
            for parent in (Path("/Library"), Path("/System/Library"), home / "Library"):
                yield from jdk_homes(parent / "Java" / "JavaVirtualMachines", 1)
            for brew in (Path("/opt/homebrew"), Path("/usr/local")):
                for installation in sorted((brew / "opt").glob("openjdk*")):
                    yield from jdk_homes(installation / "libexec", 1)
        else:
            for base in ("/usr/lib/jvm", "/usr/lib64/jvm", "/usr/local/lib/jvm", "/usr/java",
                         "/usr/local/java", "/opt/java", "/opt/jdk"):
                yield from jdk_homes(Path(base), 2)
            for folder in (Path("/opt"), Path("/usr/local")):
                for pattern in ("jdk*", "openjdk*", "*temurin*", "*corretto*", "*zulu*", "*msopenjdk*"):
                    for installation in sorted(folder.glob(pattern)):
                        yield from jdk_homes(installation, 1)
            for vendor in ("microsoft", "amazon", "azul", "eclipse-adoptium"):
                yield from jdk_homes(Path("/opt") / vendor, 2)
        sdkman = Path(os.environ.get("SDKMAN_DIR") or home / ".sdkman")
        asdf = Path(os.environ.get("ASDF_DATA_DIR") or home / ".asdf")
        mise = Path(os.environ.get("MISE_DATA_DIR") or home / ".local" / "share" / "mise")
        for folder in (sdkman / "candidates" / "java", asdf / "installs" / "java", mise / "installs" / "java"):
            yield from jdk_homes(folder, 1)
    yield from jdk_homes(home / ".jdks", 1)


def java_candidates(jdk_home: Path | None) -> Iterator[tuple[Path, str]]:
    if jdk_home is not None:
        yield java_in(java_home_layout(jdk_home.expanduser())), "--jdk-home"
        return
    if value := os.environ.get("JAVA_HOME"):
        yield java_in(java_home_layout(Path(value.strip().strip('"')).expanduser())), "JAVA_HOME"
    for directory in os.get_exec_path():
        if directory:
            java = Path(directory.strip('"')) / executable_name("java")
            if java.is_file():
                yield java, "PATH"
    if os.name == "nt":
        for home in registry_homes():
            java = java_in(java_home_layout(home))
            if java.is_file():
                yield java, "Windows Registry"
    if platform.system() == "Darwin":
        for home in mac_java_homes():
            yield java_in(home), "macOS java_home"
    for home in standard_homes():
        yield java_in(home), "standard install location"


def tool_in(home: Path, name: str) -> Path | None:
    path = home / "bin" / executable_name(name)
    if path.is_file() and path.resolve().is_relative_to(home):
        return path
    return None


def decode_output(value: bytes) -> str:
    try:
        return value.decode("utf-8")
    except UnicodeDecodeError:
        return value.decode(locale.getpreferredencoding(False), errors="replace")


def tool_output(*command: Path | str) -> str:
    result = subprocess.run(
        [str(part) for part in command], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        timeout=PROBE_TIMEOUT, check=False,
    )
    output = decode_output(result.stdout).strip()
    if result.returncode:
        raise ValueError(f"{command[0]} returned {result.returncode}:\n{output}")
    return output


def java_identity(java: Path) -> tuple[Path, int, str]:
    properties = tool_output(java, "-XshowSettings:properties", "-version")
    fields = dict(re.findall(r"^\s*(java\.(?:home|version|specification\.version))\s*=\s*(.+)$",
                             properties, re.MULTILINE))
    try:
        home = Path(fields["java.home"].strip()).resolve()
        version = fields["java.version"].strip()
        spec = fields["java.specification.version"].strip()
        major = int(spec.removeprefix("1.").split(".", 1)[0])
    except (KeyError, ValueError) as exc:
        raise ValueError(f"Could not read Java version and installation root from {java}") from exc
    return home, major, version


def compiler_for(home: Path, java: Path, modules: set[str]) -> tuple[Path | str, ...]:
    if javac := tool_in(home, "javac"):
        return (javac,)
    if "jdk.compiler" in modules:
        return (java, "-m", "jdk.compiler/com.sun.tools.javac.Main")
    raise ValueError("javac and the jdk.compiler module are both missing")


def probe_optional_tool(home: Path, name: str) -> tuple[Path | None, str | None]:
    try:
        if tool := tool_in(home, name):
            return tool, tool_output(tool, "--version")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"{name} is unavailable in {home}: {exc}", flush=True)
    return None, None


def probe_jdk(home: Path, major: int, version: str, source: str) -> Jdk:
    if major < MINIMUM_JAVA:
        raise ValueError(f"runtime is older than Java {MINIMUM_JAVA}")
    java = tool_in(home, "java")
    if java is None:
        raise ValueError(f"Java reported an installation without an in-tree launcher: {home}")
    modules = {line.split("@", 1)[0] for line in tool_output(java, "--list-modules").splitlines()}
    if "java.desktop" not in modules:
        raise ValueError("the java.desktop module is missing")
    compiler = compiler_for(home, java, modules)
    javac_version = tool_output(*compiler, "-version")
    with tempfile.TemporaryDirectory(prefix="dragonball-jdk-check-") as temp:
        folder = Path(temp)
        probe = folder / "DesktopBuildProbe.java"
        probe.write_text(PROBE_SOURCE, encoding="utf-8")
        tool_output(*compiler, "--release", str(MINIMUM_JAVA), "-d", folder, probe)
        result = tool_output(java, *JAVA_OPTIONS, "-Djava.awt.headless=true", "-cp", folder, "DesktopBuildProbe")
        if "desktop-build-probe-ok" not in result.splitlines():
            raise ValueError("the compiled Java desktop probe did not execute successfully")

    jar, jar_version = probe_optional_tool(home, "jar")
    jlink, jlink_version = probe_optional_tool(home, "jlink")
    jpackage, jpackage_version = probe_optional_tool(home, "jpackage")
    awt_library = AWT_LIBRARIES.get(platform.system())
    has_gui = awt_library is not None and (home / awt_library).is_file()
    print(f"  javac {javac_version.removeprefix('javac ')} ({compiler[0]})", flush=True)
    print(f"  jar {(jar_version or 'unavailable').removeprefix('jar ')} | jlink {jlink_version or 'unavailable'} | "
          f"jpackage {jpackage_version or 'unavailable'}", flush=True)
    print(f"  Compatible: javac --release {MINIMUM_JAVA}, Java AWT and ISO-8859-1 verified; "
          f"desktop GUI library {'present' if has_gui else 'missing'}.", flush=True)
    return Jdk(home, major, java, compiler, jar, jlink, jpackage, version,
               javac_version, jpackage_version, has_gui, source)


def discover_jdks(jdk_home: Path | None = None, java_version: int | None = None) -> Iterator[Jdk]:
    """Try configured JDKs first, continuing when a discovered candidate fails its probe."""
    java_paths = set()
    homes = set()
    found = False
    print(f"Minimum desktop Java: {MINIMUM_JAVA}", flush=True)
    for java, source in java_candidates(jdk_home):
        try:
            canonical = java.resolve()
            if canonical in java_paths:
                continue
            java_paths.add(canonical)
            home, major, version = java_identity(java.absolute())
            if home in homes:
                continue
            homes.add(home)
            print(f"Java {version} | JDK {home} | {source}", flush=True)
            if java_version is not None and major != java_version:
                print(f"  Skipped: requested Java {java_version}.", flush=True)
                continue
            jdk = probe_jdk(home, major, version, source)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print(f"  Incompatible Java candidate {java} ({source}): {exc}", flush=True)
            continue
        found = True
        yield jdk
    if not found:
        requirement = f"Java {java_version}" if java_version is not None else f"Java {MINIMUM_JAVA}+"
        raise ValueError(f"No compatible {requirement} JDK found. Use --jdk-home PATH to select an installation.")
