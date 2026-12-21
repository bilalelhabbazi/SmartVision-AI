package com.smartvision.session;

import java.util.List;

public record SessionDetailDto(SessionDto session, Integer imageWidth, Integer imageHeight,
                               List<DetectionDto> detections, List<AlertDto> alerts) {
}
