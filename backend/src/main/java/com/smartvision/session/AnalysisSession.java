package com.smartvision.session;

import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "analysis_sessions")
public class AnalysisSession {
    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;
    private UUID userId;
    @Enumerated(EnumType.STRING)
    private AnalysisType analysisType;
    @Enumerated(EnumType.STRING)
    private SessionStatus status = SessionStatus.CREEE;
    private int progress;
    private String modelVersion;
    private Integer imageWidth;
    private Integer imageHeight;
    private Double avgLatencyMs;
    private int totalDetections;
    /** Niveau de risque le plus élevé rencontré. */
    @Enumerated(EnumType.STRING)
    private RiskLevel riskSummary;
    private String errorMessage;
    private Instant startedAt = Instant.now();
    private Instant updatedAt = startedAt;
    private Instant completedAt;

    protected AnalysisSession() {
    }

    AnalysisSession(UUID userId, AnalysisType type) {
        this.userId = userId;
        this.analysisType = type;
    }

    void apply(ResultPayload r) {
        status = r.status();
        if (r.progress() != null) {
            progress = r.progress();
        }
        if (r.modelVersion() != null) {
            modelVersion = r.modelVersion();
        }
        if (r.imageWidth() != null && r.imageHeight() != null) {
            imageWidth = r.imageWidth();
            imageHeight = r.imageHeight();
        }
        if (r.avgLatencyMs() != null) {
            avgLatencyMs = r.avgLatencyMs();
        }
        updatedAt = Instant.now();
        if (status.isFinal()) {
            progress = 100;
            completedAt = updatedAt;
        }
        if (status == SessionStatus.ECHEC) {
            String message = r.error() == null ? null : r.error().message();
            errorMessage = message == null ? "L'analyse a échoué."
                    : message.substring(0, Math.min(message.length(), 500));
        }
    }

    void summarize(int detections, RiskLevel highest) {
        totalDetections = detections;
        riskSummary = highest;
    }

    SessionDto toDto() {
        return new SessionDto(id, analysisType, status, progress, modelVersion, startedAt, completedAt,
                totalDetections, riskSummary, errorMessage);
    }

    public UUID getId() { return id; }
    public AnalysisType getAnalysisType() { return analysisType; }
    public SessionStatus getStatus() { return status; }
    public Integer getImageWidth() { return imageWidth; }
    public Integer getImageHeight() { return imageHeight; }
    public Instant getUpdatedAt() { return updatedAt; }
}
