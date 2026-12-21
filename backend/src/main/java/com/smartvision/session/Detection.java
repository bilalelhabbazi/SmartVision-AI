package com.smartvision.session;

import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

@Entity
@Table(name = "detections")
class Detection {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
    private UUID sessionId;
    private Integer trackId;
    private Integer frameNumber;
    private Integer timeMs;
    private String className;
    private double confidence;
    private double x1;
    private double y1;
    private double x2;
    private double y2;
    @Enumerated(EnumType.STRING)
    private Zone spatialZone;
    private double riskScore;
    @Enumerated(EnumType.STRING)
    private RiskLevel riskLevel;
    private Instant detectedAt;

    protected Detection() {
    }

    Detection(UUID sessionId, DetectionDto d) {
        this.sessionId = sessionId;
        this.trackId = d.trackId();
        update(d);
    }

    void update(DetectionDto d) {
        frameNumber = d.frameNumber();
        timeMs = d.timeMs();
        className = d.className();
        confidence = d.confidence();
        x1 = d.bbox().get(0);
        y1 = d.bbox().get(1);
        x2 = d.bbox().get(2);
        y2 = d.bbox().get(3);
        spatialZone = d.zone();
        riskScore = d.riskScore();
        riskLevel = d.riskLevel();
        detectedAt = Instant.now();
    }

    DetectionDto toDto() {
        return new DetectionDto(trackId, frameNumber, className, confidence, List.of(x1, y1, x2, y2),
                spatialZone, riskScore, riskLevel, timeMs);
    }

    Integer getTrackId() { return trackId; }
    RiskLevel getRiskLevel() { return riskLevel; }
    double getRiskScore() { return riskScore; }
}
