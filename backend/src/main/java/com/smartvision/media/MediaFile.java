package com.smartvision.media;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "media_files")
public class MediaFile {
    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;
    private UUID sessionId;
    private String filePath;
    private String fileType;
    private long fileSize;
    private Instant uploadedAt;
    private Instant expiresAt;

    protected MediaFile() {
    }

    public MediaFile(UUID sessionId, String filePath, String fileType, long fileSize, Instant expiresAt) {
        this.sessionId = sessionId;
        this.filePath = filePath;
        this.fileType = fileType;
        this.fileSize = fileSize;
        this.uploadedAt = Instant.now();
        this.expiresAt = expiresAt;
    }

    public String getFilePath() { return filePath; }
    public String getFileType() { return fileType; }
}
