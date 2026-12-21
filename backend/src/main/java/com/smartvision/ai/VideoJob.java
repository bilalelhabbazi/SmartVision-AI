package com.smartvision.ai;

import com.smartvision.common.ErrorBody;
import com.smartvision.session.AlertDto;
import com.smartvision.session.DetectionDto;
import java.util.List;

/** docs/api/schemas.yaml, VideoJob. */
public record VideoJob(String status, Integer progress, String modelVersion, Double avgLatencyMs,
                       Integer imageWidth, Integer imageHeight, List<DetectionDto> detections,
                       List<AlertDto> alerts, ErrorBody error) {
}
