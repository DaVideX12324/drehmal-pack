import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HexFormat;
import java.util.List;
import java.util.zip.Deflater;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/**
 * Kopia folderu mods przed aktualizacją. Kopia powstaje tylko wtedy, gdy zawartość mods zmieniła się
 * od poprzedniej kopii (porównanie po nazwach, rozmiarach i datach plików). Trzyma MAX_BACKUPS ostatnich.
 */
final class ModsBackup {

    private static final Path MODS_DIR = Paths.get("mods");
    private static final Path BACKUP_DIR = Paths.get("mods_kopie");
    private static final Path LAST_SIGNATURE = BACKUP_DIR.resolve("ostatnia_kopia.txt");
    private static final int MAX_BACKUPS = 5;
    private static final DateTimeFormatter NAME_FORMAT = DateTimeFormatter.ofPattern("yyyy-MM-dd_HH-mm-ss");

    private ModsBackup() {
    }

    static void run() throws IOException {
        if (!Files.isDirectory(MODS_DIR)) {
            return;
        }
        List<Path> files = listModFiles();
        String signature = signatureOf(files);
        if (signature.equals(readLastSignature())) {
            return;  // nic się nie zmieniło od ostatniej kopii
        }

        Files.createDirectories(BACKUP_DIR);
        Path zip = uniqueBackupPath("mods_" + LocalDateTime.now().format(NAME_FORMAT));
        writeZip(zip, files);
        Files.write(LAST_SIGNATURE, signature.getBytes(StandardCharsets.UTF_8));
        Log.info("kopia mods: " + zip + " (" + files.size() + " plikow)");

        removeOldBackups();
    }

    /** Nigdy nie nadpisuje istniejącej kopii (dwa starty w tej samej sekundzie). */
    private static Path uniqueBackupPath(String baseName) {
        Path candidate = BACKUP_DIR.resolve(baseName + ".zip");
        int counter = 2;
        while (Files.exists(candidate)) {
            candidate = BACKUP_DIR.resolve(baseName + "_" + counter + ".zip");
            counter++;
        }
        return candidate;
    }

    private static List<Path> listModFiles() throws IOException {
        List<Path> files = new ArrayList<>();
        try (DirectoryStream<Path> entries = Files.newDirectoryStream(MODS_DIR)) {
            for (Path entry : entries) {
                if (Files.isRegularFile(entry)) {
                    files.add(entry);
                }
            }
        }
        Collections.sort(files);
        return files;
    }

    private static String signatureOf(List<Path> files) throws IOException {
        StringBuilder text = new StringBuilder();
        for (Path file : files) {
            text.append(file.getFileName()).append('|')
                .append(Files.size(file)).append('|')
                .append(Files.getLastModifiedTime(file).toMillis()).append('\n');
        }
        try {
            MessageDigest sha256 = MessageDigest.getInstance("SHA-256");
            return HexFormat.of().formatHex(sha256.digest(text.toString().getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(impossible);
        }
    }

    private static String readLastSignature() throws IOException {
        if (!Files.exists(LAST_SIGNATURE)) {
            return "";
        }
        return new String(Files.readAllBytes(LAST_SIGNATURE), StandardCharsets.UTF_8).trim();
    }

    /** Jary są już skompresowane, więc pakujemy bez kompresji — szybko, a rozmiar prawie ten sam. */
    private static void writeZip(Path zip, List<Path> files) throws IOException {
        try (OutputStream output = Files.newOutputStream(zip);
             ZipOutputStream zipOutput = new ZipOutputStream(output)) {
            zipOutput.setLevel(Deflater.NO_COMPRESSION);
            for (Path file : files) {
                zipOutput.putNextEntry(new ZipEntry("mods/" + file.getFileName()));
                Files.copy(file, zipOutput);
                zipOutput.closeEntry();
            }
        }
    }

    private static void removeOldBackups() throws IOException {
        List<Path> backups = new ArrayList<>();
        try (DirectoryStream<Path> entries = Files.newDirectoryStream(BACKUP_DIR, "mods_*.zip")) {
            for (Path entry : entries) {
                backups.add(entry);
            }
        }
        Collections.sort(backups);  // nazwy zawierają datę, więc sortowanie = od najstarszej
        while (backups.size() > MAX_BACKUPS) {
            Path oldest = backups.remove(0);
            Files.delete(oldest);
            Log.info("usunieto stara kopie: " + oldest.getFileName());
        }
    }
}
