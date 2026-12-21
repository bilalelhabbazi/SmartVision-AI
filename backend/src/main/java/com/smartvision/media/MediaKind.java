package com.smartvision.media;

import java.util.Optional;

/** Type réel d'un fichier, d'après ses premiers octets et non d'après son nom. */
public enum MediaKind {
    JPEG("image/jpeg", ".jpg", false),
    PNG("image/png", ".png", false),
    MP4("video/mp4", ".mp4", true),
    WEBM("video/webm", ".webm", true);

    public static final int HEADER_SIZE = 12;

    public final String mimeType;
    public final String extension;
    public final boolean video;

    MediaKind(String mimeType, String extension, boolean video) {
        this.mimeType = mimeType;
        this.extension = extension;
        this.video = video;
    }

    public static Optional<MediaKind> detect(byte[] h) {
        if (startsWith(h, 0, 0xFF, 0xD8, 0xFF)) {
            return Optional.of(JPEG);
        }
        if (startsWith(h, 0, 0x89, 'P', 'N', 'G', 0x0D, 0x0A, 0x1A, 0x0A)) {
            return Optional.of(PNG);
        }
        if (startsWith(h, 4, 'f', 't', 'y', 'p')) {
            return Optional.of(MP4);
        }
        if (startsWith(h, 0, 0x1A, 0x45, 0xDF, 0xA3)) {
            return Optional.of(WEBM);
        }
        return Optional.empty();
    }

    private static boolean startsWith(byte[] data, int offset, int... expected) {
        if (data.length < offset + expected.length) {
            return false;
        }
        for (int i = 0; i < expected.length; i++) {
            if ((data[offset + i] & 0xFF) != expected[i]) {
                return false;
            }
        }
        return true;
    }
}
