/*
 * SPDX-License-Identifier: GPL-3.0-or-later
 * FreeJ2ME-Plus and its bundled dependencies have separate source notices.
 */
package dev.dragonball.desktop;

import java.io.File;
import java.io.IOException;
import java.net.URLEncoder;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import javax.microedition.io.ConnectionNotFoundException;
import javax.microedition.io.Connector;
import org.recompile.freej2me.FreeJ2ME;
import org.recompile.mobile.Mobile;

public final class DesktopLauncher {
    private static final String VERSION = "2.0.0";
    private static final String GAME_JAR = "dragonball-game.jar";
    private static final String EMULATOR_ENCODING = "ISO_8859_1";

    private DesktopLauncher() {}

    public static void main(String[] args) throws Exception {
        Path game = launcherJar().getParent().resolve(GAME_JAR).toRealPath();
        if (args.length == 1 && args[0].equals("--version")) {
            System.out.printf("DragonBallOnline %s | Java %s | %s%n",
                    VERSION, Runtime.version(), game);
            return;
        }
        if (args.length == 1 && args[0].equals("--check-offline")) {
            checkEncoding();
            checkOffline();
            return;
        }
        if (args.length != 0) {
            throw new IllegalArgumentException("Expected no arguments, --version or --check-offline");
        }

        checkEncoding();
        Path profile = profileDirectory();
        Files.createDirectories(profile.resolve("freej2me_system"));
        System.setProperty("dragonball.profile", profile + File.separator);
        System.setProperty("dragonball.game", game.toString());
        String location = URLEncoder.encode(game.toUri().toASCIIString(), StandardCharsets.ISO_8859_1);
        FreeJ2ME.main(new String[] { location, "0", "320", "480", "1" });
    }

    public static void closeGame() {
        if (Mobile.midlet != null) {
            try {
                Mobile.midlet.requestDestroy(true);
            } catch (Exception error) {
                System.err.println("Game shutdown failed: " + error.getMessage());
            }
        }
    }

    public static void restartGame() {
        closeGame();
        try {
            String program = isWindows() ? "java.exe" : "java";
            Path java = Path.of(System.getProperty("java.home"), "bin", program);
            new ProcessBuilder(java.toString(), "-Dfile.encoding=" + EMULATOR_ENCODING,
                    "-jar", launcherJar().toString()).start();
        } catch (Exception error) {
            System.err.println("Reopen DragonBallOnline to restart: " + error.getMessage());
        }
        System.exit(0);
    }

    private static Path launcherJar() throws Exception {
        return Path.of(DesktopLauncher.class.getProtectionDomain()
                .getCodeSource().getLocation().toURI()).toRealPath();
    }

    private static void checkEncoding() {
        Charset encoding = Charset.defaultCharset();
        if (!StandardCharsets.ISO_8859_1.equals(encoding)) {
            throw new IllegalStateException("FreeJ2ME-Plus requires ISO-8859-1 encoding, but the runtime uses "
                    + encoding + ". Launch with the packaged executable or script.");
        }
        // FreeJ2ME-Plus compares this property's spelling to its legacy alias.
        System.setProperty("file.encoding", EMULATOR_ENCODING);
    }

    private static void checkOffline() throws IOException {
        for (String address : new String[] {"https://localhost/", "socket://127.0.0.1:14445",
                "datagram://127.0.0.1:22123", "dojanetstub://localhost/"}) {
            try {
                Connector.open(address).close();
                throw new IllegalStateException("Unexpected connection accepted: " + address);
            } catch (ConnectionNotFoundException expected) {
                System.out.println("Blocked by offline adapter: " + address);
            }
        }
    }

    private static Path profileDirectory() {
        Path home = Path.of(System.getProperty("user.home"));
        if (System.getProperty("os.name").toLowerCase(Locale.ROOT).startsWith("mac")) {
            return home.resolve("Library/Application Support/DragonBallOnline");
        }
        String base = System.getenv(isWindows() ? "LOCALAPPDATA" : "XDG_DATA_HOME");
        if (base != null && !base.isBlank() && Path.of(base).isAbsolute()) {
            return Path.of(base).resolve("DragonBallOnline");
        }
        return isWindows()
                ? home.resolve("AppData/Local/DragonBallOnline")
                : home.resolve(".local/share/DragonBallOnline");
    }

    private static boolean isWindows() {
        return System.getProperty("os.name").toLowerCase(Locale.ROOT).startsWith("windows");
    }
}
