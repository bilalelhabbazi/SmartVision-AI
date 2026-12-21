package com.smartvision.ai;

import com.smartvision.session.AlertDto;
import com.smartvision.session.DetectionDto;
import java.util.List;

/** docs/api/schemas.yaml, DetectionResult. */
public record ImageResult(String modelVersion, Integer imageWidth, Integer imageHeight, Double inferenceMs,
                          List<DetectionDto> detections, AlertDto alert) {
}
