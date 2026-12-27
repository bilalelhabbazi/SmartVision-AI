package com.smartvision.config;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.concurrent.TimeUnit;
import javax.sql.DataSource;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/** Mesure pour Prometheus : 1 si PostgreSQL répond, sinon 0. */
@Component
class DatabaseProbe {
    private final DataSource database;
    private volatile int up;

    DatabaseProbe(DataSource database, MeterRegistry registry) {
        this.database = database;
        Gauge.builder("smartvision.database.up", () -> up).description("1 si PostgreSQL répond").register(registry);
    }

    // Vérification à part : une base arrêtée ne bloque pas la lecture des mesures
    @Scheduled(fixedDelay = 10, timeUnit = TimeUnit.SECONDS)
    void check() {
        try (Connection c = database.getConnection()) {
            up = c.isValid(3) ? 1 : 0;
        } catch (SQLException e) {
            up = 0;
        }
    }
}
