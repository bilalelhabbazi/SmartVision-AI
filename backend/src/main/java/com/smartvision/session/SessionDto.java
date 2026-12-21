package com.smartvision.session;

import java.time.Instant;
import java.util.UUID;

public record SessionDto(UUID id, AnalysisType type, SessionStatus status, int progress, String modelVersion,
                         Instant startedAt, Instant completedAt, int totalDetections, RiskLevel highestRisk,
                         String errorMessage) {
}
