import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashSet;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;
import org.microemu.android.asm.AndroidProducer;
import org.microemu.android.asm.MethodRenamer;

public final class PrepareMidlet {
    private static final String MANIFEST = "META-INF/MANIFEST.MF";

    public static void main(String[] args) throws IOException {
        if (args.length != 3) {
            throw new IllegalArgumentException("Usage: PrepareMidlet game.jar android-classes.jar resources-dir");
        }
        Path resources = Path.of(args[2]).toAbsolutePath().normalize();
        try (ZipFile game = new ZipFile(args[0])) {
            MethodRenamer.Builder builder = new MethodRenamer.Builder();
            Set<String> names = new HashSet<>();
            for (ZipEntry entry : game.stream().toList()) {
                String name = entry.getName();
                if (!names.add(name)) {
                    throw new IOException("Duplicate game archive entry: " + name);
                }
                resourcePath(resources, name);
                if (!entry.isDirectory() && name.endsWith(".class")) {
                    builder.addClass(read(game, entry));
                }
            }
            if (!names.contains(MANIFEST) || !names.contains("main/GameMidlet.class")) {
                throw new IOException("Missing game manifest or main MIDlet");
            }
            writeOutput(game, builder.build(), Path.of(args[1]), resources);
        }
    }

    private static void writeOutput(ZipFile game, MethodRenamer renamer, Path classJar, Path resources)
            throws IOException {
        int classes = 0;
        int files = 0;
        try (ZipOutputStream jar = new ZipOutputStream(Files.newOutputStream(classJar))) {
            for (ZipEntry entry : game.stream().toList()) {
                if (entry.isDirectory()) {
                    continue;
                }
                String name = entry.getName();
                if (name.endsWith(".class")) {
                    ZipEntry target = new ZipEntry(name);
                    target.setTime(0L);
                    jar.putNextEntry(target);
                    jar.write(AndroidProducer.instrument(read(game, entry), name, renamer));
                    jar.closeEntry();
                    classes++;
                } else {
                    String path = name.equals(MANIFEST) ? "MIDLET-META-INF/MANIFEST.MF" : name;
                    Path target = resourcePath(resources, path);
                    Files.createDirectories(target.getParent());
                    try (var bytes = game.getInputStream(entry)) {
                        Files.copy(bytes, target);
                    }
                    files++;
                }
            }
        }
        System.out.printf("Prepared %d Android-compatible classes and %d original resource files.%n", classes, files);
    }

    private static byte[] read(ZipFile game, ZipEntry entry) throws IOException {
        try (var stream = game.getInputStream(entry)) {
            return stream.readAllBytes();
        }
    }

    private static Path resourcePath(Path resources, String name) throws IOException {
        if (name.indexOf('\\') >= 0 || name.indexOf(':') >= 0 || name.startsWith("/")) {
            throw new IOException("Invalid game archive path: " + name);
        }
        Path target = resources.resolve(name).normalize();
        if (!target.startsWith(resources) || target.equals(resources)) {
            throw new IOException("Invalid game archive path: " + name);
        }
        return target;
    }
}
