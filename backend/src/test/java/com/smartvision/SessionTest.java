package com.smartvision;

import static org.assertj.core.api.Assertions.assertThat;

import com.smartvision.auth.TokenService;
import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.io.SequenceInputStream;
import java.net.http.HttpRequest.BodyPublishers;
import java.time.Instant;
import java.util.Arrays;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

class SessionTest extends ApiTest {
    static final String IMAGE_RESULT = """
            {"modelVersion":"modele-1","imageWidth":810,"imageHeight":1080,"inferenceMs":80.5,
             "detections":[%s,%s],"alert":{"trackId":null,"message":"Bus, devant","level":"ELEVE"}}"""
            .formatted(detection(null, "personne", "MOYEN", 0.5), detection(null, "bus", "ELEVE", 0.93));

    static String results(String status, String detections, String alerts) {
        return "{\"status\":\"%s\",\"progress\":40,\"modelVersion\":\"modele-1\",\"detections\":[%s],\"alerts\":[%s]}"
                .formatted(status, detections, alerts);
    }

    @Test
    void image_analysee_et_enregistree() {
        var a = account();
        String id = session(a, "IMAGE");
        FakeAi.reply(200, IMAGE_RESULT);
        var r = upload(a, id, JPEG);
        assertThat(r.status()).isEqualTo(200);
        assertThat(FakeAi.requests).singleElement().asString().startsWith("POST /detect").contains("name=\"file\"")
                .doesNotContain("x.jpg");

        var stored = get("/api/sessions/" + id, a.token()).json();
        assertThat(stored).isEqualTo(r.json());
        var s = stored.path("session");
        assertThat(s.path("status").asString()).isEqualTo("TERMINEE");
        assertThat(s.path("totalDetections").asInt()).isEqualTo(2);
        assertThat(s.path("highestRisk").asString()).isEqualTo("ELEVE");
        assertThat(s.path("completedAt").asString()).isNotBlank();
        assertThat(stored.path("imageWidth").asInt()).isEqualTo(810);
        assertThat(stored.path("detections").get(0).path("class").asString()).isEqualTo("bus");
        assertThat(stored.path("detections").get(0).path("bbox").get(0).asDouble()).isEqualTo(1.5);
        assertThat(stored.path("alerts").get(0).path("message").asString()).isEqualTo("Bus, devant");

        assertThat(upload(a, id, JPEG).status()).isEqualTo(409);
        var media = get("/api/sessions/" + id + "/media", a.token());
        assertThat(media.raw().body()).isEqualTo(JPEG);
        assertThat(media.raw().headers().firstValue("Content-Type")).contains("image/jpeg");
        assertThat(media.raw().headers().firstValue("X-Content-Type-Options")).contains("nosniff");
    }

    @Test
    void fichiers_refuses_avant_l_analyse() {
        var a = account();
        String image = session(a, "IMAGE");
        assertThat(upload(a, image, "GIF89a-------".getBytes()).status()).isEqualTo(415);
        assertThat(upload(a, image, MP4).status()).isEqualTo(415);
        assertThat(upload(a, image, new byte[0]).status()).isEqualTo(400);
        byte[] big = new byte[10 * 1024 * 1024 + 1];
        System.arraycopy(JPEG, 0, big, 0, JPEG.length);
        assertThat(upload(a, image, big).status()).isEqualTo(413);
        assertThat(upload(a, session(a, "VIDEO"), JPEG).status()).isEqualTo(415);
        assertThat(upload(a, session(a, "LIVE"), JPEG).status()).isEqualTo(409);
        assertThat(FakeAi.requests).isEmpty();
        // Rien n'est consommé : un bon fichier passe ensuite
        FakeAi.reply(200, IMAGE_RESULT);
        assertThat(upload(a, image, JPEG).status()).isEqualTo(200);
    }

    @Test
    void fichier_de_plus_de_100_mo_refuse() {
        var a = account();
        long size = 100L * 1024 * 1024 + 1;
        var content = new SequenceInputStream(new ByteArrayInputStream(MP4),
                new BoundedZeros(size - MP4.length));
        var r = upload(a, session(a, "VIDEO"), BodyPublishers.ofInputStream(() -> content));
        assertThat(r.status()).isEqualTo(413);
        assertThat(r.code()).isEqualTo("FILE_TOO_LARGE");
    }

    /** Flux de zéros, pour ne pas garder 100 Mo en mémoire. */
    private static final class BoundedZeros extends InputStream {
        private long left;

        BoundedZeros(long size) {
            left = size;
        }

        @Override
        public int read() {
            return left-- > 0 ? 0 : -1;
        }

        @Override
        public int read(byte[] b, int off, int len) {
            if (left <= 0) {
                return -1;
            }
            int n = (int) Math.min(left, len);
            Arrays.fill(b, off, off + n, (byte) 0);
            left -= n;
            return n;
        }
    }

    @Test
    void panne_du_service_ia_permet_de_reessayer() throws Exception {
        var a = account();
        String id = session(a, "IMAGE");
        long before = storedFiles();
        FakeAi.reply(500, "erreur interne");
        var r = upload(a, id, JPEG);
        assertThat(r.status()).isEqualTo(503);
        assertThat(r.code()).isEqualTo("AI_UNAVAILABLE");
        assertThat(storedFiles()).isEqualTo(before);
        FakeAi.reply(200, IMAGE_RESULT);
        assertThat(upload(a, id, JPEG).status()).isEqualTo(200);
    }

    @Test
    void image_endommagee_met_la_session_en_echec() throws Exception {
        var a = account();
        String id = session(a, "IMAGE");
        long before = storedFiles();
        FakeAi.reply(422, "{\"code\":\"CORRUPTED_IMAGE\",\"message\":\"L'image est endommagée.\"}");
        var r = upload(a, id, JPEG);
        assertThat(r.status()).isEqualTo(422);
        assertThat(r.code()).isEqualTo("CORRUPTED_IMAGE");
        var s = get("/api/sessions/" + id, a.token()).json().path("session");
        assertThat(s.path("status").asString()).isEqualTo("ECHEC");
        assertThat(s.path("errorMessage").asString()).isEqualTo("L'image est endommagée.");
        assertThat(storedFiles()).isEqualTo(before);
    }

    @Test
    void video_suivie_jusqu_au_resultat() {
        var a = account();
        String id = session(a, "VIDEO");
        FakeAi.reply(202, "{\"sessionId\":\"" + id + "\",\"status\":\"EN_ATTENTE\"}");
        var r = upload(a, id, MP4);
        assertThat(r.status()).isEqualTo(202);
        assertThat(r.json().path("status").asString()).isEqualTo("EN_COURS");
        assertThat(FakeAi.requests.getFirst()).startsWith("POST /videos").contains(id);

        FakeAi.reply(200, "{\"sessionId\":\"" + id + "\",\"status\":\"EN_COURS\",\"progress\":45}");
        assertThat(get("/api/sessions/" + id, a.token()).json().path("session").path("progress").asInt()).isEqualTo(45);

        String done = results("TERMINEE", detection(1, "bus", "ELEVE", 0.9),
                "{\"trackId\":1,\"message\":\"Bus, devant\",\"level\":\"ELEVE\",\"timeMs\":200}");
        assertThat(push(id, INTERNAL_KEY, done).status()).isEqualTo(204);
        assertThat(push(id, INTERNAL_KEY, done).status()).isEqualTo(204);   // envoi répété sans effet
        var d = get("/api/sessions/" + id, a.token()).json();
        assertThat(d.path("session").path("status").asString()).isEqualTo("TERMINEE");
        assertThat(d.path("session").path("progress").asInt()).isEqualTo(100);
        assertThat(d.path("detections").size()).isEqualTo(1);
        assertThat(d.path("alerts").size()).isEqualTo(1);
        assertThat(d.path("alerts").get(0).path("trackId").asInt()).isEqualTo(1);
        assertThat(d.path("alerts").get(0).path("timeMs").asInt()).isEqualTo(200);
    }

    @Test
    void resultat_video_non_transmis_rattrape_a_la_lecture() {
        var a = account();
        String id = session(a, "VIDEO");
        FakeAi.reply(202, "{}");
        upload(a, id, MP4);
        FakeAi.reply(200, results("TERMINEE", detection(1, "bus", "ELEVE", 0.9), ""));
        assertThat(get("/api/sessions/" + id, a.token()).json().path("session").path("status").asString())
                .isEqualTo("TERMINEE");
    }

    @Test
    void video_perdue_par_le_service_ia_finit_en_echec() {
        var a = account();
        String id = session(a, "VIDEO");
        FakeAi.reply(202, "{}");
        upload(a, id, MP4);
        FakeAi.reply(404, "{\"code\":\"NOT_FOUND\",\"message\":\"inconnue\"}");
        assertThat(get("/api/sessions/" + id, a.token()).json().path("session").path("status").asString())
                .isEqualTo("EN_COURS");
        db.update("update analysis_sessions set updated_at = now() - interval '3 minutes' where id = ?::uuid", id);
        assertThat(get("/api/sessions/" + id, a.token()).json().path("session").path("status").asString())
                .isEqualTo("ECHEC");
    }

    @Test
    void direct_ticket_puis_envois_successifs() {
        var a = account();
        var created = call("POST", "/api/sessions", a.token(), "{\"type\":\"LIVE\"}").json();
        String id = created.path("session").path("id").asString();
        var ticket = NimbusJwtDecoder.withSecretKey(TokenService.key(TICKET_SECRET))
                .macAlgorithm(MacAlgorithm.HS256).build().decode(created.path("streamTicket").asString());
        assertThat(ticket.getSubject()).isEqualTo(id);
        assertThat(ticket.getAudience()).containsExactly("stream");
        assertThat(ticket.getId()).isNotBlank();
        assertThat(ticket.getExpiresAt()).isBefore(Instant.now().plusSeconds(61));

        push(id, INTERNAL_KEY, results("EN_COURS", detection(7, "chien", "FAIBLE", 0.3), ""));
        push(id, INTERNAL_KEY, results("EN_COURS",
                detection(7, "chien", "MOYEN", 0.6) + "," + detection(8, "bus", "ELEVE", 0.8), ""));
        var d = get("/api/sessions/" + id, a.token()).json();
        assertThat(d.path("session").path("status").asString()).isEqualTo("EN_COURS");
        assertThat(d.path("detections").size()).isEqualTo(2);      // une ligne par objet suivi
        assertThat(d.path("detections").get(1).path("riskLevel").asString()).isEqualTo("MOYEN");
    }

    @Test
    void nouveau_ticket_tant_que_le_direct_n_est_pas_termine() {
        var a = account();
        var other = account();
        String id = session(a, "LIVE");
        String path = "/api/sessions/" + id + "/ticket";
        var first = call("POST", path, a.token(), null).json().path("streamTicket").asString();
        var second = call("POST", path, a.token(), null).json().path("streamTicket").asString();
        assertThat(first).isNotBlank().isNotEqualTo(second);
        assertThat(call("POST", path, other.token(), null).status()).isEqualTo(404);
        assertThat(call("POST", "/api/sessions/" + session(a, "IMAGE") + "/ticket", a.token(), null).status())
                .isEqualTo(409);
        push(id, INTERNAL_KEY, results("TERMINEE", "", ""));
        assertThat(call("POST", path, a.token(), null).json().path("code").asString()).isEqualTo("SESSION_CLOSED");
    }

    @Test
    void route_interne_protegee() {
        var a = account();
        String id = session(a, "LIVE");
        String body = results("EN_COURS", "", "");
        assertThat(push(id, null, body).status()).isEqualTo(401);
        assertThat(push(id, "mauvaise-cle", body).status()).isEqualTo(401);
        assertThat(call("POST", "/internal/sessions/" + id + "/results", a.token(), body).status()).isEqualTo(401);
        assertThat(push(UUID.randomUUID().toString(), INTERNAL_KEY, body).status()).isEqualTo(404);
        assertThat(push(id, INTERNAL_KEY, results("EN_COURS", "{\"class\":\"bus\"}", "")).status()).isEqualTo(400);
    }

    @Test
    void un_utilisateur_ne_voit_pas_les_sessions_d_un_autre() {
        var owner = account();
        var other = account();
        String id = session(owner, "IMAGE");
        FakeAi.reply(200, IMAGE_RESULT);
        upload(owner, id, JPEG);
        String path = "/api/sessions/" + id;
        assertThat(List.of(get(path, other.token()).status(), get(path + "/media", other.token()).status(),
                call("DELETE", path, other.token(), null).status(), upload(other, id, JPEG).status()))
                .containsOnly(404);
        assertThat(get("/api/sessions", other.token()).json().path("total").asInt()).isZero();
        assertThat(get(path, owner.token()).status()).isEqualTo(200);
    }

    @Test
    void historique_pagine_du_plus_recent_au_plus_ancien() {
        var a = account();
        session(a, "IMAGE");
        session(a, "VIDEO");
        String last = session(a, "LIVE");
        var page = get("/api/sessions?page=0&size=2", a.token()).json();
        assertThat(page.path("total").asInt()).isEqualTo(3);
        assertThat(page.path("items").size()).isEqualTo(2);
        assertThat(page.path("items").get(0).path("id").asString()).isEqualTo(last);
        assertThat(get("/api/sessions?size=101", a.token()).status()).isEqualTo(400);
        assertThat(get("/api/sessions?page=-1", a.token()).status()).isEqualTo(400);
        assertThat(get("/api/sessions?page=abc", a.token()).status()).isEqualTo(400);
    }

    @Test
    void supprimer_une_session_efface_le_fichier() throws Exception {
        var a = account();
        long before = storedFiles();
        String id = session(a, "IMAGE");
        FakeAi.reply(200, IMAGE_RESULT);
        upload(a, id, JPEG);
        assertThat(call("DELETE", "/api/sessions/" + id, a.token(), null).status()).isEqualTo(204);
        assertThat(storedFiles()).isEqualTo(before);
        assertThat(get("/api/sessions/" + id, a.token()).status()).isEqualTo(404);
    }

    @Test
    void requetes_invalides() {
        var a = account();
        assertThat(call("POST", "/api/sessions", a.token(), "{\"type\":\"AUTRE\"}").status()).isEqualTo(400);
        assertThat(call("POST", "/api/sessions", a.token(), "{}").status()).isEqualTo(400);
        assertThat(get("/api/sessions/pas-un-uuid", a.token()).status()).isEqualTo(400);
        assertThat(get("/api/inconnu", a.token()).status()).isEqualTo(404);
        assertThat(call("PUT", "/api/sessions", a.token(), "{}").status()).isEqualTo(405);
    }
}
