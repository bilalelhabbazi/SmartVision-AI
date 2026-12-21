package com.smartvision.session;

import jakarta.persistence.LockModeType;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.transaction.annotation.Transactional;

public interface SessionRepository extends JpaRepository<AnalysisSession, UUID> {
    /** Toute lecture pour un utilisateur passe par ici : la session d'un autre est introuvable. */
    Optional<AnalysisSession> findByIdAndUserId(UUID id, UUID userId);

    Page<AnalysisSession> findByUserIdOrderByStartedAtDesc(UUID userId, Pageable page);

    List<AnalysisSession> findByStatusAndUpdatedAtBefore(SessionStatus status, Instant limit);

    List<AnalysisSession> findByStatusAndAnalysisType(SessionStatus status, AnalysisType type);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select s from AnalysisSession s where s.id = :id")
    Optional<AnalysisSession> lock(UUID id);

    /** Change l'état seulement s'il vaut encore `from`. Renvoie 1 pour un seul appelant. */
    @Transactional
    @Modifying
    @Query("update AnalysisSession s set s.status = :to, s.updatedAt = :now where s.id = :id and s.status = :from")
    int move(UUID id, SessionStatus from, SessionStatus to, Instant now);

    @Transactional
    @Modifying
    @Query("delete from AnalysisSession s where s.id = :id")
    void deleteWithData(UUID id);
}
