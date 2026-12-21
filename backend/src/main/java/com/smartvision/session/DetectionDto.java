package com.smartvision.session;

import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.List;

/** docs/api/schemas.yaml, Detection. */
public record DetectionDto(
        Integer trackId,
        Integer frameNumber,
        @JsonProperty("class") @NotBlank @Size(max = 40) String className,
        @NotNull @DecimalMin("0") @DecimalMax("1") Double confidence,
        @NotNull @Size(min = 4, max = 4) List<@NotNull Double> bbox,
        @NotNull Zone zone,
        @NotNull @DecimalMin("0") @DecimalMax("1") Double riskScore,
        @NotNull RiskLevel riskLevel,
        Integer timeMs) {
}
