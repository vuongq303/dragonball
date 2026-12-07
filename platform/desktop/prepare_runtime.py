"""Apply the desktop launch policy to a copy of pinned FreeJ2ME-Plus."""

from pathlib import Path


def replace(source: Path, old: str, new: str) -> None:
    contents = source.read_text(encoding="utf-8")
    if contents.count(old) != 1:
        raise ValueError(f"Pinned source no longer matches expected code in {source.name}")
    source.write_text(contents.replace(old, new), encoding="utf-8")


def configure_profile(source: Path) -> None:
    for parent, filename, old, new in (
        ("org/recompile/mobile", "MobilePlatform.java", 'public String dataPath = "";',
         'public String dataPath = System.getProperty("dragonball.profile", "");'),
        ("org/recompile/mobile", "Mobile.java", 'String LOG_FILE = "freej2me_system"',
         'String LOG_FILE = System.getProperty("dragonball.profile", "") + "freej2me_system"'),
        ("org/recompile/freej2me", "Config.java", 'String systemPath = "freej2me_system/";',
         'String systemPath = System.getProperty("dragonball.profile", "") + "freej2me_system/";'),
        ("javax/microedition/io/file", "FileSystemRegistry.java",
         'String SYSTEM_ROOT = "freej2me_system" + File.separatorChar;',
         'String SYSTEM_ROOT = System.getProperty("dragonball.profile", "") + "freej2me_system" + File.separatorChar;'),
    ):
        replace(source / parent / filename, old, new)


def restrict_connections(source: Path) -> None:
    connector = source / "javax/microedition/io/Connector.java"
    replace(
        connector,
        'if (name.startsWith("http://") || name.startsWith("https://") || name.startsWith("socket://")) { return new HttpConnectionImpl(name); }',
        '''if (name.startsWith("http://") || name.startsWith("https://") ||
            name.startsWith("socket://") || name.startsWith("datagram://") ||
            name.startsWith("dojanetstub://")) {
            throw new ConnectionNotFoundException("Networking is unavailable in the offline desktop build");
        }''',
    )
    replace(connector, '\t\tif(name.startsWith("dojanetstub://")) { return new HttpConnectionImpl(name); }\n', "")

    file_connection = source / "javax/microedition/io/file/FileConnectionImpl.java"
    contents = file_connection.read_text(encoding="utf-8")
    start = contents.index("private File resolveLocalFile(String url)")
    end = contents.index("public boolean isOpen()", start)
    contents = contents[:start] + '''private File resolveLocalFile(String url) throws IOException
    {
        String path = url.substring("file://".length());
        if (path.startsWith("localhost/")) path = path.substring("localhost/".length());
        else if (!path.startsWith("/")) throw new IOException("Unsupported file authority");

        path = URLDecoder.decode(path, Mobile.textEncoding).replace('\\\\', '/');
        while (path.startsWith("/")) path = path.substring(1);
        if (path.startsWith("c:/")) path = path.substring(3);
        if (path.indexOf(':') >= 0) throw new IOException("Unsupported file path");

        return requireLocalFile(new File(FileSystemRegistry.SYSTEM_ROOT, path));
    }

    private File requireLocalFile(File candidate) throws IOException
    {
        File root = new File(FileSystemRegistry.SYSTEM_ROOT).getCanonicalFile();
        File resolved = candidate.getCanonicalFile();
        if (!resolved.toPath().startsWith(root.toPath())) {
            throw new IOException("Path outside the application data directory");
        }
        return resolved;
    }

    ''' + contents[end:]
    file_connection.write_text(contents, encoding="utf-8")
    replace(file_connection, "File target = new File(localFile.getParentFile(), newName);",
            "File target = requireLocalFile(new File(localFile.getParentFile(), newName));")
    replace(file_connection, "localFile = parent;", "localFile = requireLocalFile(parent);")
    replace(file_connection, "localFile = new File(localFile, fileName);",
            "localFile = requireLocalFile(new File(localFile, fileName));")


def configure_fixed_game(source: Path) -> None:
    desktop = source / "org/recompile/freej2me/FreeJ2ME.java"
    replace(desktop, "try { checkExtInputFile(); }",
            'try { if (System.getProperty("dragonball.game") == null) checkExtInputFile(); }')
    replace(desktop, "public static void closeApp()\n\t{",
            '''public static void closeApp()
    {
        if (System.getProperty("dragonball.game") != null) {
            dev.dragonball.desktop.DesktopLauncher.closeGame();
            System.exit(0);
        }''')
    replace(desktop, 'if (isSupportedFile(file.getName()))',
            'if (System.getProperty("dragonball.game") == null && isSupportedFile(file.getName()))')
    mobile = source / "org/recompile/mobile/Mobile.java"
    replace(mobile, "public static void restartApp()\n\t{",
            '''public static void restartApp()
    {
        if (System.getProperty("dragonball.game") != null) {
            dev.dragonball.desktop.DesktopLauncher.restartGame();
            return;
        }''')

    gui = source / "org/recompile/freej2me/FJGUI.java"
    replace(gui, 'if (command.equals("Open"))\n\t\t\t{',
            '''if (command.equals("Open"))
            {
                if (System.getProperty("dragonball.game") != null) return;''')
    replace(gui, 'else if (command.equals("OpenSp"))\n\t\t\t{',
            '''else if (command.equals("OpenSp"))
            {
                if (System.getProperty("dragonball.game") != null) return;''')
    replace(gui, 'else if(command.equals("Exit")) { System.exit(0); }',
            '''else if(command.equals("Exit")) {
                if (System.getProperty("dragonball.game") != null) {
                    dev.dragonball.desktop.DesktopLauncher.closeGame();
                }
                System.exit(0);
            }''')
    replace(
        gui,
        "public void loadJarFile(String jarpath)\n\t{\n\t\tjarfile = jarpath;",
        '''public void loadJarFile(String jarpath)
    {
        String configured = System.getProperty("dragonball.game");
        if (configured != null) {
            try {
                java.nio.file.Path candidate = jarpath.startsWith("file:")
                    ? java.nio.file.Path.of(java.net.URI.create(jarpath))
                    : java.nio.file.Path.of(jarpath);
                if (!candidate.toAbsolutePath().normalize().equals(java.nio.file.Path.of(configured))) {
                    return;
                }
            } catch (IllegalArgumentException invalidPath) {
                return;
            }
        }
        jarfile = jarpath;''',
    )


def prepare_runtime(source: Path) -> None:
    configure_profile(source)
    restrict_connections(source)
    configure_fixed_game(source)
