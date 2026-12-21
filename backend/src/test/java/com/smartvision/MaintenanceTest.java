package com.smartvision;

import static org.assertj.core.api.Assertions.assertThat;

import com.smartvision.session.MaintenanceRunner;
import java.nio.file.Files;
import java.nio.file.attribute.FileTime;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

class MaintenanceTest extends ApiTest {
    @Autowired
    MaintenanceRunner jobs;

    @Test
    void medias_effaces_apres_30_jours_mais_historique_conserve() throws Exception {
        var a = account();
        String id = session(a, "IMAGE");
        FakeAi.reply(200, SessionTest.IMAGE_RESULT);
        upload(a, id, JPEG);
        jobs.purgeExpiredData();
        assertThat(get("/api/sessions/" + id + "/media", a.token()).status()).isEqualTo(200);

        db.update("update media_files set expires_at = now() - interval '1 second' where session_id = ?::uuid", id);
        var orphan = Files.write(MEDIA.resolve("orphelin.jpg"), JPEG);
        Files.setLastModifiedTime(orphan, FileTime.from(Instant.now().minus(Duration.ofDays(31))));
        jobs.purgeExpiredData();
        assertThat(get("/api/sessions/" + id + "/media", a.token()).status()).isEqualTo(404);
        assertThat(get("/api/sessions/" + id, a.token()).json().path("detections").size()).isEqualTo(2);
        assertThat(orphan).doesNotExist();
    }

    @Test
    void sessions_abandonnees_fermees() {
        var a = account();
        String image = session(a, "IMAGE");
        String live = session(a, "LIVE");
        String recent = session(a, "LIVE");
        db.update("update analysis_sessions set status = 'EN_COURS', updated_at = now() - interval '11 minutes' "
                + "where id in (?::uuid, ?::uuid)", image, live);
        db.update("update analysis_sessions set status = 'EN_COURS' where id = ?::uuid", recent);
        jobs.closeAbandonedSessions();
        assertThat(status(a, image)).isEqualTo("ECHEC");
        assertThat(status(a, live)).isEqualTo("TERMINEE");
        assertThat(status(a, recent)).isEqualTo("EN_COURS");
    }

    private String status(Account a, String id) {
        return get("/api/sessions/" + id, a.token()).json().path("session").path("status").asString();
    }
}
