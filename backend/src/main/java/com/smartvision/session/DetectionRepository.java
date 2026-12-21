package com.smartvision.session;

import java.util.List;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

interface DetectionRepository extends JpaRepository<Detection, Long> {
    List<Detection> findBySessionId(UUID sessionId);
}
