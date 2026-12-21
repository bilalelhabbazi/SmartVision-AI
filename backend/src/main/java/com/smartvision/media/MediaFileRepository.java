package com.smartvision.media;

import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.transaction.annotation.Transactional;

public interface MediaFileRepository extends JpaRepository<MediaFile, UUID> {
    Optional<MediaFile> findBySessionId(UUID sessionId);

    @Query("select m.filePath from MediaFile m where m.sessionId in "
            + "(select s.id from AnalysisSession s where s.userId = :userId)")
    List<String> findPathsByUser(UUID userId);

    List<MediaFile> findByExpiresAtBefore(Instant now);

    @Transactional
    @Modifying
    @Query("delete from MediaFile m where m.sessionId = :sessionId")
    void deleteBySession(UUID sessionId);
}
