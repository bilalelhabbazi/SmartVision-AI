package com.smartvision.session;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

/** docs/api/schemas.yaml, Alert. */
public record AlertDto(
        Integer trackId,
        @NotBlank @Size(max = 200) String message,
        @NotNull RiskLevel level,
        Integer timeMs) {
}
