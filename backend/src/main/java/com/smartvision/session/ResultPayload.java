package com.smartvision.session;

import com.smartvision.common.ErrorBody;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.List;

/** Résultats envoyés par le service IA. */
public record ResultPayload(
        @NotNull SessionStatus status,
        @Min(0) @Max(100) Integer progress,
        @Size(max = 100) String modelVersion,
        Double avgLatencyMs,
        Integer imageWidth,
        Integer imageHeight,
        List<@Valid DetectionDto> detections,
        List<@Valid AlertDto> alerts,
        ErrorBody error) {

    public ResultPayload {
        detections = detections == null ? List.of() : detections;
        alerts = alerts == null ? List.of() : alerts;
    }
}
