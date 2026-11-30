import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/**
 * Agent Javy uruchamiany PO unsup (kolejność -javaagent w parametrach JVM):
 *   -javaagent:unsup.jar -javaagent:drehmal-dedupe.jar
 *
 * Szuka w mods/ jarów z tym samym id moda (fabric.mod.json). Z każdej grupy duplikatów zostawia plik
 * z paczki (ten, którym zarządza unsup — lista w .unsup-state.json, sekcja "lastState"), a resztę
 * przenosi do mods_duplikaty/. Gdy żaden z duplikatów nie jest z paczki, zostaje najnowszy plik.
 */
public final class DuplicateModsAgent {

    private static final String LOG_PREFIX = "[drehmal-dedupe] ";
    private static final Path MODS_DIR = Paths.get("mods");
    private static final Path DUPLICATES_DIR = Paths.get("mods_duplikaty");
    private static final Path UNSUP_STATE = Paths.get(".unsup-state.json");

    private static final Pattern MOD_ID = Pattern.compile("\"id\"\\s*:\\s*\"([^\"]+)\"");
    private static final Pattern LAST_STATE_START = Pattern.compile("\"lastState\"\\s*:\\s*\\{");
    private static final Pattern STATE_KEY = Pattern.compile("\"([^\"]+)\"\\s*:");

    private DuplicateModsAgent() {
    }

    public static void premain(String argument) {
        try {
            removeDuplicates();
        } catch (Exception error) {
            // agent nigdy nie może zablokować startu gry
            log("blad, pomijam sprawdzanie duplikatow: " + error);
        }
    }

    private static void removeDuplicates() throws IOException {
        if (!Files.isDirectory(MODS_DIR)) {
            return;
        }
        Set<String> packFiles = readPackFileNames();
        Map<String, List<Path>> jarsByModId = groupJarsByModId();

        int moved = 0;
        for (Map.Entry<String, List<Path>> group : jarsByModId.entrySet()) {
            List<Path> jars = group.getValue();
            if (jars.size() < 2) {
                continue;
            }
            Path keeper = chooseJarToKeep(jars, packFiles);
            for (Path jar : jars) {
                if (!jar.equals(keeper)) {
                    moveAside(jar);
                    log(group.getKey() + ": zostaje " + keeper.getFileName() + ", odlozony " + jar.getFileName());
                    moved++;
                }
            }
        }
        if (moved > 0) {
            log("odlozono " + moved + " zdublowanych modow do " + DUPLICATES_DIR);
        }
    }

    /** Nazwy plików z mods/, którymi zarządza unsup (czyli pochodzące z paczki). */
    private static Set<String> readPackFileNames() throws IOException {
        Set<String> names = new HashSet<>();
        if (!Files.exists(UNSUP_STATE)) {
            return names;
        }
        String json = new String(Files.readAllBytes(UNSUP_STATE), StandardCharsets.UTF_8);
        Matcher start = LAST_STATE_START.matcher(json);
        if (!start.find()) {
            return names;
        }
        // wartości w lastState to same napisy z hashami, więc pierwszy '}' zamyka sekcję
        int end = json.indexOf('}', start.end());
        String section = json.substring(start.end(), end);
        Matcher key = STATE_KEY.matcher(section);
        while (key.find()) {
            String path = key.group(1);
            if (path.startsWith("mods/")) {
                names.add(path.substring("mods/".length()));
            }
        }
        return names;
    }

    private static Map<String, List<Path>> groupJarsByModId() throws IOException {
        Map<String, List<Path>> groups = new LinkedHashMap<>();
        try (DirectoryStream<Path> jars = Files.newDirectoryStream(MODS_DIR, "*.jar")) {
            for (Path jar : jars) {
                String modId = readModId(jar);
                if (modId != null) {
                    groups.computeIfAbsent(modId, id -> new ArrayList<>()).add(jar);
                }
            }
        }
        return groups;
    }

    private static String readModId(Path jar) {
        try (ZipFile zip = new ZipFile(jar.toFile())) {
            ZipEntry entry = zip.getEntry("fabric.mod.json");
            if (entry == null) {
                return null;
            }
            try (InputStream input = zip.getInputStream(entry)) {
                String json = new String(input.readAllBytes(), StandardCharsets.UTF_8);
                Matcher match = MOD_ID.matcher(json);
                return match.find() ? match.group(1) : null;
            }
        } catch (IOException error) {
            return null;
        }
    }

    private static Path chooseJarToKeep(List<Path> jars, Set<String> packFiles) throws IOException {
        for (Path jar : jars) {
            if (packFiles.contains(jar.getFileName().toString())) {
                return jar;
            }
        }
        Path newest = jars.get(0);
        for (Path jar : jars) {
            if (Files.getLastModifiedTime(jar).compareTo(Files.getLastModifiedTime(newest)) > 0) {
                newest = jar;
            }
        }
        return newest;
    }

    private static void moveAside(Path jar) throws IOException {
        Files.createDirectories(DUPLICATES_DIR);
        Files.move(jar, DUPLICATES_DIR.resolve(jar.getFileName()), StandardCopyOption.REPLACE_EXISTING);
    }

    private static void log(String message) {
        System.out.println(LOG_PREFIX + message);
    }
}
