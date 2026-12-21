package com.smartvision.session;

import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "alerts")
class Alert {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private UUID sessionId;
    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "detection_id")
    private Detection detection;
    private String message;
    @Enumerated(EnumType.STRING)
    private RiskLevel level;
    private Integer timeMs;
    private Instant createdAt = Instant.now();

    protected Alert() {
    }

    Alert(UUID sessionId, AlertDto a, Detection detection) {
        this.sessionId = sessionId;
        this.detection = detection;
        this.message = a.message();
        this.level = a.level();
        this.timeMs = a.timeMs();
    }

    AlertDto toDto() {
        return new AlertDto(detection == null ? null : detection.getTrackId(), message, level, timeMs);
    }
}
