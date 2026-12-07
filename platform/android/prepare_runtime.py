"""Scope the pinned J2ME Loader runtime to this offline Android app."""
import re

APP_ID = "dev.dragonball.offline"


def change(path, transform):
    path.write_text(transform(path.read_text(encoding="utf-8")), encoding="utf-8")


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected upstream source near {old!r}")
    return text.replace(old, new, 1)


def replace_section(text, first, following, replacement=""):
    start = text.index(first)
    end = text.index(following, start + len(first))
    return text[:start] + replacement + text[end:]


def configure_manifest(text):
    text = replace_once(text, "    <application>", """    <uses-permission tools:node="removeAll" />
    <uses-permission-sdk-23 tools:node="removeAll" />

    <application android:usesCleartextTraffic="false"
        tools:remove="android:requestLegacyExternalStorage,android:preserveLegacyExternalStorage"
        tools:replace="android:usesCleartextTraffic">
        <activity android:name=".config.ConfigActivity"
            android:exported="false"
            tools:replace="android:exported" />
        <provider android:name=".storage.DocumentProvider" tools:node="remove" />""")
    return replace_once(text, '            android:exported="true"',
                        '            android:exported="true" android:screenOrientation="sensorLandscape"')


def configure_application(text):
    text = re.sub(r"^import org\.acra\..+\n", "", text, flags=re.MULTILINE)
    text = replace_section(text, "\tprivate static final String[] VALID_SIGNATURES", "\tprivate static EmulatorApplication")
    text = replace_section(text, "\t\tACRA.init(", "\t\tSharedPreferences sp")
    text = replace_section(text, '\t@SuppressLint("PackageManagerGetSignatures")', "\tvoid setNightMode(")
    for unused in ("android.annotation.SuppressLint", "android.content.pm.PackageInfo",
                   "android.content.pm.PackageManager", "android.content.pm.Signature",
                   "java.math.BigInteger", "java.security.MessageDigest",
                   "java.security.NoSuchAlgorithmException", "java.util.Arrays"):
        text = replace_once(text, f"import {unused};\n", "")
    return text


def configure_gradle(text):
    text = replace_once(text, "    compileSdk COMPILE_SDK", "    compileSdk COMPILE_SDK\n    buildToolsVersion '37.0.0'")
    text = replace_once(text, 'applicationId "com.example.androidlet.${apkName.toLowerCase()}"',
                        f'applicationId "{APP_ID}"')
    text = replace_once(text, "            signingConfig signingConfigs.release",
                        "            if (rootProject.file('keystore.properties').isFile()) {\n"
                        "                signingConfig signingConfigs.release\n"
                        "            }")
    return replace_once(text, "    implementation 'ch.acra:acra-dialog:5.14.2'\n", "")


def configure_midlet(text):
    return replace_section(
        text, "\tpublic boolean platformRequest(", "\tprivate void parseJavaAppProtocol(",
        """\tpublic boolean platformRequest(String url) throws ConnectionNotFoundException {
        throw new ConnectionNotFoundException("External applications are unavailable in this offline build");
    }

""",
    )


def configure_micro_activity(text):
    text = re.sub(r"^import org\.acra\..+\n", "", text, flags=re.MULTILINE)
    return replace_section(text, "\t\t\t\t\tErrorReporter errorReporter", "\t\t\t\t\tMidletThread.create(")


def configure_micro_loader(text):
    text = re.sub(r"^import org\.acra\..+\n", "", text, flags=re.MULTILINE)
    text = replace_section(text, "\t\tErrorReporter errorReporter", "\t\tMIDlet.initProps(attr);")
    return replace_once(text, "return params.orientation;", "return params.orientation == 0 ? 3 : params.orientation;")


def configure_connector(text):
    replacement = """    private static org.microemu.microedition.io.ConnectorDelegate offlineFactory(String name) throws ConnectionNotFoundException {
        if (name == null || !name.startsWith("file:///")) {
            throw new ConnectionNotFoundException("Only application-local files are available offline");
        }
        return ImplFactory.getCGFImplementation(name);
    }

"""
    text = text.replace("ImplFactory.getCGFImplementation(name)", "offlineFactory(name)")
    return replace_once(text, "\tpublic static Connection open(String name)", replacement + "\tpublic static Connection open(String name)")


def configure_storage(text):
    text = replace_section(text, "\t\tSCREENSHOTS_DIR = ", "\t\tinitDirs(path);",
                           """        SCREENSHOTS_DIR = new File(context.getFilesDir(), "screenshots").getPath();
        String path = context.getFilesDir().getPath();
""")
    text = replace_once(text, '\t\tpreferences.registerOnSharedPreferenceChangeListener(sPrefListener);', "")
    text = replace_section(text, "\t@Keep\n\tprivate static final SharedPreferences.OnSharedPreferenceChangeListener",
                           "\tstatic {")
    return replace_section(text, "\tpublic static String getFsExternalDir()", "\tpublic static void startApp(",
                           """    public static String getFsExternalDir() {
        return emulatorDir + FS_DIR + "e/";
    }

""")


def configure_file_connection(text):
    text = replace_once(text, "file = new File(fsRootPath, path);",
                        "file = requireLocalFile(new File(fsRootPath, path));")
    text = replace_once(text, "File newFile = new File(file.getParentFile(), newName);",
                        "File newFile = requireLocalFile(new File(file.getParentFile(), newName));")
    text = replace_once(text, "\t\tfile = newFile;\n\t\tpath = newPath;",
                        "\t\tfile = requireLocalFile(newFile);\n\t\tpath = newPath;")
    return replace_once(text, "\tprivate String getFsRoot() {", """    private File requireLocalFile(File candidate) throws IOException {
        File root = new File(getFsRoot()).getCanonicalFile();
        File resolved = candidate.getCanonicalFile();
        if (!resolved.equals(root) && !resolved.getPath().startsWith(root.getPath() + File.separator)) {
            throw new IOException("FileConnection must stay within the application data directory");
        }
        return resolved;
    }

    private String getFsRoot() {""")


def prepare_runtime(project):
    app = project / "app"
    src = app / "src/main/java"
    change(app / "src/midlet/AndroidManifest.xml", configure_manifest)
    change(app / "build.gradle", configure_gradle)
    change(project / "settings.gradle", lambda text: replace_once(
        text.replace("        mavenLocal()\n", ""),
        "plugins {\n    id 'org.gradle.toolchains.foojay-resolver-convention' version '0.10.0'\n}\n", ""))
    change(src / "ru/playsoftware/j2meloader/EmulatorApplication.java", configure_application)
    change(src / "ru/playsoftware/j2meloader/config/Config.java", configure_storage)
    change(src / "javax/microedition/midlet/MIDlet.java", configure_midlet)
    change(src / "javax/microedition/shell/MicroActivity.java", configure_micro_activity)
    change(src / "javax/microedition/shell/MicroLoader.java", configure_micro_loader)
    change(src / "javax/microedition/io/Connector.java", configure_connector)
    change(src / "org/microemu/cldc/file/FileSystemFileConnection.java", configure_file_connection)
    crashes = src / "ru/playsoftware/j2meloader/crashes"
    for reporter in crashes.glob("*.java"):
        reporter.unlink()
