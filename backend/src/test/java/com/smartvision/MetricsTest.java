package com.smartvision;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class MetricsTest extends ApiTest {
    @Test
    void mesures_lisibles_sans_donnee_personnelle() throws InterruptedException {
        var a = account();
        String id = UUID.randomUUID().toString();
        get("/api/sessions/" + id, a.token());
        String text = metrics();
        for (int i = 0; i < 50 && !text.contains("smartvision_database_up 1.0"); i++) {
            Thread.sleep(100);
            text = metrics();
        }
        assertThat(text).contains("smartvision_database_up 1.0", "jvm_memory_committed_bytes", "process_cpu_usage",
                "hikaricp_connections_active");
        // Adresse modèle, jamais l'adresse réelle : un identifiant ne doit pas apparaître
        assertThat(text).containsPattern(
                "http_server_requests_seconds_bucket\\{[^}]*status=\"404\"[^}]*uri=\"/api/sessions/\\{id}\"[^}]*le=\"3.0\"");
        assertThat(text).doesNotContain(id).doesNotContain(a.email());
    }

    @Test
    void autres_routes_techniques_fermees() {
        assertThat(get("/actuator/env", null).status()).isEqualTo(401);
        assertThat(get("/actuator/metrics", null).status()).isEqualTo(401);
    }

    private String metrics() {
        var r = get("/actuator/prometheus", null);
        assertThat(r.status()).isEqualTo(200);
        return new String(r.raw().body(), StandardCharsets.UTF_8);
    }
}
