package com.smartvision.media;

import com.smartvision.config.AppProperties;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.multipart.MultipartFile;

/** Fichiers importés, renommés et rangés hors de tout répertoire public. */
@Component
public class MediaStorage {
    private static final Logger log = LoggerFactory.getLogger(MediaStorage.class);
    private final Path dir;

    MediaStorage(AppProperties props) throws IOException {
        this.dir = Files.createDirectories(props.mediaDir()).toAbsolutePath().normalize();
    }

    /** Enregistre le fichier sous un nom aléatoire et renvoie ce nom. */
    public String store(MultipartFile file, MediaKind kind) {
        String name = UUID.randomUUID() + kind.extension;
        try (InputStream in = file.getInputStream()) {
            Files.copy(in, dir.resolve(name));
        } catch (IOException e) {
            delete(name);
            throw new UncheckedIOException(e);
        }
        return name;
    }

    public Path resolve(String name) {
        return dir.resolve(name);
    }

    public void delete(String name) {
        try {
            Files.deleteIfExists(dir.resolve(name));
        } catch (IOException e) {
            log.warn("Fichier {} non supprimé, nouvel essai au prochain nettoyage", name, e);
        }
    }

    /** Filet de sécurité : efface tout fichier plus ancien que la durée de conservation. */
    public void deleteOlderThan(Instant limit) {
        try (var files = Files.list(dir)) {
            files.filter(Files::isRegularFile).filter(f -> modified(f).isBefore(limit))
                    .forEach(f -> delete(f.getFileName().toString()));
        } catch (IOException e) {
            log.warn("Nettoyage des médias impossible", e);
        }
    }

    private static Instant modified(Path file) {
        try {
            return Files.getLastModifiedTime(file).toInstant();
        } catch (IOException e) {
            return Instant.now();   // supprimé entre-temps
        }
    }
}
