package com.smartvision.config;

import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.util.unit.DataSize;
import org.springframework.validation.annotation.Validated;

/** Réglages de l'application. Un secret trop court empêche le démarrage. */
@Validated
@ConfigurationProperties("app")
public record AppProperties(
        @NotNull @Size(min = 32, message = "32 caractères au minimum") String jwtSecret,
        @NotNull @Size(min = 32, message = "32 caractères au minimum") String streamTicketSecret,
        @NotNull @Size(min = 32, message = "32 caractères au minimum") String internalApiKey,
        Duration accessTokenTtl,
        Duration refreshTokenTtl,
        Duration streamTicketTtl,
        boolean cookieSecure,
        List<String> corsOrigins,
        String aiServiceUrl,
        Path mediaDir,
        Duration mediaRetention,
        DataSize maxImageSize,
        DataSize maxVideoSize) {
}
