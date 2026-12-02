package com.max2idea.android.qube.main;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.os.StatFs;
import android.util.Log;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

public final class Android11GuestInstaller {
    private static final String TAG = "Android11GuestInstaller";
    private static final String RELEASES_API =
            "https://api.github.com/repos/768ull/aosp-android/releases?per_page=30";
    private static final String RELEASE_PREFIX = "android11-guest-image-";
    private static final String ARCHIVE_NAME = "Android11-AOSP-ARM64-QEMU-guest.zip";
    private static final String INSTALL_DIR_NAME = "android11-guest";
    private static final String MARKER_NAME = "INSTALLATION_TAG.txt";
    private static final ExecutorService EXECUTOR = Executors.newSingleThreadExecutor();
    private static final Handler MAIN = new Handler(Looper.getMainLooper());
    private static final String[] REQUIRED_FILES = {
            "system.qcow2", "kernel-ranchu", "ramdisk.img", "vendor.img",
            "encryptionkey.img", "encryptionkey.qcow2", "userdata.img",
            "userdata.qcow2", "cache.qcow2", "VerifiedBootParams.textproto",
            "build.prop", "SHA256SUMS.txt"
    };

    public interface Listener {
        void onProgress(String message, int percent);
        void onInstalled(File guestDirectory, String releaseTag);
        void onError(String message);
    }

    private Android11GuestInstaller() { }

    public static File getInstalledDirectory(Context context) {
        return new File(context.getFilesDir(), INSTALL_DIR_NAME);
    }

    public static void ensureInstalled(final Context context, final Listener listener) {
        final Context appContext = context.getApplicationContext();
        EXECUTOR.execute(new Runnable() {
            @Override
            public void run() {
                try {
                    File installed = getInstalledDirectory(appContext);
                    String installedTag = readInstalledTag(installed);
                    if (isUsableInstallation(installed)) {
                        postInstalled(listener, installed, installedTag);
                        return;
                    }
                    postProgress(listener, "Consultando a versão da imagem Android 11…", 0);
                    ReleaseAsset asset = findLatestGuestRelease();
                    if (asset == null) {
                        throw new IllegalStateException(
                                "A imagem convidada ainda não foi publicada no GitHub Releases.");
                    }
                    long required = asset.size > 0 ? asset.size * 2L + 192L * 1024L * 1024L : 1400L * 1024L * 1024L;
                    StatFs storage = new StatFs(appContext.getFilesDir().getAbsolutePath());
                    long available = storage.getAvailableBytes();
                    if (available < required) {
                        throw new IllegalStateException(
                                "Espaço insuficiente. Libere pelo menos "
                                + (required / (1024L * 1024L)) + " MB no armazenamento interno.");
                    }

                    File zipFile = new File(appContext.getCacheDir(), "android11-guest-download.zip.part");
                    File stage = new File(appContext.getCacheDir(), "android11-guest-stage");
                    deleteRecursively(zipFile);
                    deleteRecursively(stage);
                    if (!stage.mkdirs()) {
                        throw new IllegalStateException("Não foi possível preparar a pasta temporária do Android 11.");
                    }

                    downloadAsset(asset.url, zipFile, asset.size, listener);
                    postProgress(listener, "Instalando e verificando os arquivos do Android 11…", 96);
                    extractArchive(zipFile, stage);
                    verifyManifest(stage);
                    verifyGuestImage(stage);

                    File marker = new File(stage, MARKER_NAME);
                    writeText(marker, asset.tag + "\n");
                    deleteRecursively(zipFile);
                    deleteRecursively(installed);
                    if (!stage.renameTo(installed)) {
                        copyDirectory(stage, installed);
                        deleteRecursively(stage);
                    }
                    if (!isUsableInstallation(installed)) {
                        throw new IllegalStateException("A instalação foi concluída, mas a validação final falhou.");
                    }
                    postProgress(listener, "Android 11 instalado. Preparando a máquina virtual…", 100);
                    postInstalled(listener, installed, asset.tag);
                } catch (Exception ex) {
                    Log.e(TAG, "Falha ao instalar a imagem convidada Android 11", ex);
                    postError(listener, ex.getMessage() == null ? ex.toString() : ex.getMessage());
                }
            }
        });
    }

    private static ReleaseAsset findLatestGuestRelease() throws Exception {
        HttpURLConnection connection = openConnection(RELEASES_API);
        connection.setRequestProperty("Accept", "application/vnd.github+json");
        String response;
        try {
            response = readFully(connection.getInputStream());
        } finally {
            connection.disconnect();
        }
        JSONArray releases = new JSONArray(response);
        ReleaseAsset best = null;
        String bestDate = "";
        for (int i = 0; i < releases.length(); i++) {
            JSONObject release = releases.getJSONObject(i);
            if (release.optBoolean("draft", false) || release.optBoolean("prerelease", false)) {
                continue;
            }
            String tag = release.optString("tag_name", "");
            if (!tag.startsWith(RELEASE_PREFIX)) {
                continue;
            }
            String published = release.optString("published_at", "");
            JSONArray assets = release.optJSONArray("assets");
            if (assets == null) {
                continue;
            }
            for (int j = 0; j < assets.length(); j++) {
                JSONObject asset = assets.getJSONObject(j);
                if (ARCHIVE_NAME.equals(asset.optString("name"))) {
                    if (best == null || published.compareTo(bestDate) > 0) {
                        best = new ReleaseAsset(
                                tag,
                                asset.getString("browser_download_url"),
                                asset.optLong("size", 0L));
                        bestDate = published;
                    }
                }
            }
        }
        return best;
    }

    private static void downloadAsset(String address, File destination, long expectedSize,
                                      final Listener listener) throws Exception {
        HttpURLConnection connection = openConnection(address);
        connection.setRequestProperty("Accept", "application/octet-stream");
        long total = connection.getContentLengthLong();
        if (total <= 0) {
            total = expectedSize;
        }
        try (InputStream input = new BufferedInputStream(connection.getInputStream());
             FileOutputStream fileOutput = new FileOutputStream(destination);
             BufferedOutputStream output = new BufferedOutputStream(fileOutput)) {
            byte[] buffer = new byte[128 * 1024];
            long downloaded = 0;
            int count;
            while ((count = input.read(buffer)) != -1) {
                output.write(buffer, 0, count);
                downloaded += count;
                if (total > 0) {
                    int percent = (int) Math.min(94, (downloaded * 94L) / total);
                    postProgress(listener,
                            "Baixando Android 11: " + formatMb(downloaded) + " / " + formatMb(total),
                            percent);
                } else {
                    postProgress(listener, "Baixando Android 11: " + formatMb(downloaded), 0);
                }
            }
            output.flush();
            if (expectedSize > 0 && downloaded != expectedSize) {
                throw new IllegalStateException("O download terminou incompleto (" + downloaded
                        + " de " + expectedSize + " bytes).");
            }
        } finally {
            connection.disconnect();
        }
        if (!destination.isFile() || destination.length() < 100L * 1024L * 1024L) {
            throw new IllegalStateException("O arquivo baixado não parece ser a imagem completa do Android 11.");
        }
    }

    private static void extractArchive(File archive, File destination) throws Exception {
        String root = destination.getCanonicalPath() + File.separator;
        try (ZipInputStream input = new ZipInputStream(new BufferedInputStream(new FileInputStream(archive)))) {
            ZipEntry entry;
            byte[] buffer = new byte[128 * 1024];
            while ((entry = input.getNextEntry()) != null) {
                File outputFile = new File(destination, entry.getName());
                String canonical = outputFile.getCanonicalPath();
                if (!canonical.equals(destination.getCanonicalPath()) && !canonical.startsWith(root)) {
                    throw new SecurityException("O pacote contém um caminho de arquivo inválido.");
                }
                if (entry.isDirectory()) {
                    if (!outputFile.exists() && !outputFile.mkdirs()) {
                        throw new IllegalStateException("Não foi possível criar uma pasta da imagem.");
                    }
                } else {
                    File parent = outputFile.getParentFile();
                    if (parent != null && !parent.exists() && !parent.mkdirs()) {
                        throw new IllegalStateException("Não foi possível criar a pasta de instalação.");
                    }
                    try (FileOutputStream fileOutput = new FileOutputStream(outputFile);
                         BufferedOutputStream output = new BufferedOutputStream(fileOutput)) {
                        int count;
                        while ((count = input.read(buffer)) != -1) {
                            output.write(buffer, 0, count);
                        }
                        output.flush();
                    }
                }
                input.closeEntry();
            }
        }
    }

    private static void verifyManifest(File directory) throws Exception {
        File manifest = new File(directory, "SHA256SUMS.txt");
        if (!manifest.isFile()) {
            throw new IllegalStateException("O manifesto SHA-256 está ausente.");
        }
        int verified = 0;
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(
                new FileInputStream(manifest), "UTF-8"))) {
            String line;
            while ((line = reader.readLine()) != null) {
                line = line.trim();
                if (line.isEmpty()) {
                    continue;
                }
                String[] parts = line.split("\\s+", 2);
                if (parts.length != 2 || !parts[0].matches("(?i)[0-9a-f]{64}")) {
                    throw new IllegalStateException("O manifesto SHA-256 está malformado.");
                }
                String name = parts[1].trim();
                if (name.startsWith("*")) {
                    name = name.substring(1);
                }
                File file = new File(directory, name);
                if (!file.isFile() || !parts[0].equalsIgnoreCase(sha256(file))) {
                    throw new IllegalStateException("Falha na verificação SHA-256 de " + name + ".");
                }
                verified++;
            }
        }
        if (verified < 10) {
            throw new IllegalStateException("O manifesto contém menos arquivos do que o esperado.");
        }
    }

    private static void verifyGuestImage(File directory) throws Exception {
        for (String name : REQUIRED_FILES) {
            File file = new File(directory, name);
            if (!file.isFile() || file.length() == 0) {
                throw new IllegalStateException("Arquivo obrigatório ausente: " + name);
            }
        }
        String build = readText(new File(directory, "build.prop"));
        if (!build.contains("ro.build.version.release=11")
                || !build.contains("ro.build.version.sdk=30")
                || !(build.contains("ro.product.cpu.abilist64=arm64-v8a")
                     || build.contains("ro.product.cpu.abi=arm64-v8a"))) {
            throw new IllegalStateException("A imagem não corresponde ao Android 11 ARM64 esperado.");
        }
    }

    private static boolean isUsableInstallation(File directory) {
        if (!new File(directory, MARKER_NAME).isFile()) {
            return false;
        }
        for (String name : REQUIRED_FILES) {
            File file = new File(directory, name);
            if (!file.isFile() || file.length() == 0) {
                return false;
            }
        }
        return true;
    }

    private static String readInstalledTag(File directory) {
        try {
            return readText(new File(directory, MARKER_NAME)).trim();
        } catch (Exception ignored) {
            return "";
        }
    }

    private static String readText(File file) throws Exception {
        StringBuilder result = new StringBuilder();
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(
                new FileInputStream(file), "UTF-8"))) {
            String line;
            while ((line = reader.readLine()) != null) {
                result.append(line).append('\n');
            }
        }
        return result.toString();
    }

    private static void writeText(File file, String value) throws Exception {
        try (FileOutputStream output = new FileOutputStream(file)) {
            output.write(value.getBytes("UTF-8"));
            output.flush();
        }
    }

    private static String sha256(File file) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream input = new BufferedInputStream(new FileInputStream(file))) {
            byte[] buffer = new byte[128 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                digest.update(buffer, 0, count);
            }
        }
        StringBuilder result = new StringBuilder();
        for (byte value : digest.digest()) {
            result.append(String.format(Locale.US, "%02x", value & 0xff));
        }
        return result.toString();
    }

    private static HttpURLConnection openConnection(String address) throws Exception {
        HttpURLConnection connection = (HttpURLConnection) new URL(address).openConnection();
        connection.setConnectTimeout(30000);
        connection.setReadTimeout(60000);
        connection.setInstanceFollowRedirects(true);
        connection.setRequestProperty("User-Agent", "Android11-VM-Guest-Installer");
        return connection;
    }

    private static String readFully(InputStream input) throws Exception {
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(input, "UTF-8"))) {
            StringBuilder result = new StringBuilder();
            String line;
            while ((line = reader.readLine()) != null) {
                result.append(line);
            }
            return result.toString();
        }
    }

    private static void copyDirectory(File source, File destination) throws Exception {
        if (!destination.exists() && !destination.mkdirs()) {
            throw new IllegalStateException("Não foi possível criar a pasta final do Android 11.");
        }
        File[] children = source.listFiles();
        if (children == null) {
            return;
        }
        for (File child : children) {
            File target = new File(destination, child.getName());
            if (child.isDirectory()) {
                copyDirectory(child, target);
            } else {
                try (InputStream input = new FileInputStream(child);
                     FileOutputStream output = new FileOutputStream(target)) {
                    byte[] buffer = new byte[128 * 1024];
                    int count;
                    while ((count = input.read(buffer)) != -1) {
                        output.write(buffer, 0, count);
                    }
                    output.flush();
                }
            }
        }
    }

    private static void deleteRecursively(File file) {
        if (file == null || !file.exists()) {
            return;
        }
        if (file.isDirectory()) {
            File[] children = file.listFiles();
            if (children != null) {
                for (File child : children) {
                    deleteRecursively(child);
                }
            }
        }
        if (!file.delete()) {
            Log.w(TAG, "Não foi possível remover: " + file.getAbsolutePath());
        }
    }

    private static String formatMb(long bytes) {
        return String.format(Locale.US, "%.0f MB", bytes / (1024.0 * 1024.0));
    }

    private static void postProgress(final Listener listener, final String message, final int percent) {
        if (listener != null) {
            MAIN.post(new Runnable() {
                @Override
                public void run() {
                    listener.onProgress(message, percent);
                }
            });
        }
    }

    private static void postInstalled(final Listener listener, final File directory, final String tag) {
        if (listener != null) {
            MAIN.post(new Runnable() {
                @Override
                public void run() {
                    listener.onInstalled(directory, tag);
                }
            });
        }
    }

    private static void postError(final Listener listener, final String message) {
        if (listener != null) {
            MAIN.post(new Runnable() {
                @Override
                public void run() {
                    listener.onError(message);
                }
            });
        }
    }

    private static final class ReleaseAsset {
        final String tag;
        final String url;
        final long size;

        ReleaseAsset(String tag, String url, long size) {
            this.tag = tag;
            this.url = url;
            this.size = size;
        }
    }
}
