package com.smartvision.session;

import java.util.List;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

interface AlertRepository extends JpaRepository<Alert, Long> {
    @Query("select a from Alert a left join fetch a.detection where a.sessionId = :sessionId order by a.id")
    List<Alert> findBySession(UUID sessionId);
}
