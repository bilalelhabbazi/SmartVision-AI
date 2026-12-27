package com.smartvision;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import tools.jackson.databind.JsonNode;

class AdminTest extends ApiTest {
    /** Le rôle se donne seulement en base, comme avec infra/postgres/scripts/role.sh. */
    Account admin() {
        var a = account();
        db.update("update users set role = 'ADMIN' where email = ?", a.email());
        return a;
    }

    String id(Account a) {
        return db.queryForObject("select id::text from users where email = ?", String.class, a.email());
    }

    Response enable(Account admin, String id, boolean enabled) {
        return call("PATCH", "/api/admin/users/" + id, admin.token(), "{\"enabled\":" + enabled + "}");
    }

    @ParameterizedTest
    @CsvSource({"GET,/api/admin/users", "GET,/api/admin/stats", "GET,/api/admin/services", "GET,/api/admin/inconnu",
            "PATCH,/api/admin/users/5f1c6d0e-7a51-4d53-9d0f-0d5f0a7f3a11"})
    void refuse_aux_utilisateurs_et_aux_visiteurs(String method, String path) {
        String body = method.equals("PATCH") ? "{\"enabled\":false}" : null;
        var user = account();
        assertThat(call(method, path, user.token(), body).status()).isEqualTo(403);
        assertThat(call(method, path, null, body).status()).isEqualTo(401);
        db.update("update users set role = 'MLOPS' where email = ?", user.email());
        assertThat(call(method, path, user.token(), body).status()).isEqualTo(403);
    }

    @Test
    void retirer_le_role_agit_aussitot() {
        var a = admin();
        assertThat(get("/api/admin/stats", a.token()).status()).isEqualTo(200);
        db.update("update users set role = 'USER' where email = ?", a.email());
        assertThat(get("/api/admin/stats", a.token()).status()).isEqualTo(403);
    }

    @Test
    void liste_et_recherche_des_comptes() {
        var admin = admin();
        var user = account();
        var found = get("/api/admin/users?search=" + user.email().toUpperCase(), admin.token()).json();
        assertThat(found.path("total").asInt()).isEqualTo(1);
        var item = found.path("items").get(0);
        assertThat(item.path("email").asString()).isEqualTo(user.email());
        assertThat(item.path("enabled").asBoolean()).isTrue();
        assertThat(item.propertyNames()).containsExactlyInAnyOrder("id", "username", "email", "role", "enabled", "createdAt");

        assertThat(get("/api/admin/users?search=%25", admin.token()).json().path("total").asInt()).isZero();
        var page = get("/api/admin/users?size=1", admin.token()).json();
        assertThat(page.path("items").size()).isEqualTo(1);
        assertThat(page.path("total").asInt()).isGreaterThanOrEqualTo(2);
        assertThat(get("/api/admin/users?size=101", admin.token()).status()).isEqualTo(400);
    }

    @Test
    void desactiver_ferme_les_connexions_et_reactiver_demande_de_se_reconnecter() {
        var admin = admin();
        var user = account();
        assertThat(enable(admin, id(user), false).json().path("enabled").asBoolean()).isFalse();
        assertThat(get("/api/users/me", user.token()).status()).isEqualTo(401);
        assertThat(cookieCall("/api/auth/refresh", user.cookie()).status()).isEqualTo(401);
        assertThat(login(user.email(), "motdepasse1").status()).isEqualTo(401);

        assertThat(enable(admin, id(user), true).json().path("enabled").asBoolean()).isTrue();
        assertThat(cookieCall("/api/auth/refresh", user.cookie()).status()).isEqualTo(401);
        assertThat(login(user.email(), "motdepasse1").status()).isEqualTo(200);
    }

    @Test
    void comptes_administrateurs_proteges_et_demandes_invalides() {
        var admin = admin();
        var other = admin();
        assertThat(enable(admin, id(admin), false).code()).isEqualTo("ADMIN_ACCOUNT");
        assertThat(enable(admin, id(other), false).status()).isEqualTo(409);
        assertThat(get("/api/users/me", other.token()).status()).isEqualTo(200);
        assertThat(enable(admin, UUID.randomUUID().toString(), false).status()).isEqualTo(404);
        assertThat(call("PATCH", "/api/admin/users/" + id(other), admin.token(), "{}").status()).isEqualTo(400);
    }

    static long named(JsonNode list, String name) {
        for (var n : list) {
            if (n.path("name").asString().equals(name)) {
                return n.path("count").asLong();
            }
        }
        return 0;
    }

    @Test
    void statistiques_anonymes() {
        var admin = admin();
        var user = account();
        var before = get("/api/admin/stats?days=7", admin.token()).json();
        String cls = "essai" + UUID.randomUUID().toString().substring(0, 8);

        session(user, "IMAGE");                                     // sans fichier : ne compte pas
        String ok = session(user, "IMAGE");
        String failed = session(user, "VIDEO");
        String old = session(user, "LIVE");
        db.update("update analysis_sessions set status='TERMINEE', model_version=?, avg_latency_ms=200 where id=?::uuid", cls, ok);
        db.update("update analysis_sessions set status='ECHEC', model_version=?, avg_latency_ms=100 where id=?::uuid", cls, failed);
        db.update("update analysis_sessions set status='TERMINEE', started_at=now()-interval '8 days' where id=?::uuid", old);
        for (String s : new String[]{ok, old}) {                    // 500 : sûrement parmi les dix classes les plus vues
            db.update("insert into detections(session_id,class_name,confidence,x1,y1,x2,y2,spatial_zone,risk_score,risk_level,detected_at)"
                    + " select ?::uuid,?,0.9,0,0,1,1,'CENTRE',0.9,'ELEVE',now() from generate_series(1,500)", s, cls);
        }
        db.update("insert into alerts(session_id,message,level,created_at) values (?::uuid,'x','ELEVE',now())", ok);

        var after = get("/api/admin/stats?days=7", admin.token()).json();
        assertThat(after.path("perDay").size()).isEqualTo(7);
        var today = after.path("perDay").get(6);
        var todayBefore = before.path("perDay").get(6);
        for (String type : new String[]{"image", "video", "failed"}) {
            assertThat(today.path(type).asLong() - todayBefore.path(type).asLong()).as(type).isEqualTo(1);
        }
        assertThat(today.path("live").asLong()).isEqualTo(todayBefore.path("live").asLong());
        assertThat(after.path("users").path("active").asLong() - before.path("users").path("active").asLong()).isEqualTo(1);
        assertThat(named(after.path("alerts"), "ELEVE") - named(before.path("alerts"), "ELEVE")).isEqualTo(1);
        assertThat(named(after.path("classes"), cls)).isEqualTo(500);
        var model = after.path("models").get(0);
        assertThat(model.path("version").asString()).isEqualTo(cls);
        assertThat(model.path("avgLatencyMs").asDouble()).isEqualTo(150);
        assertThat(after.toString()).doesNotContain(user.email()).doesNotContain(id(user)).doesNotContain(ok);
        assertThat(get("/api/admin/stats?days=0", admin.token()).status()).isEqualTo(400);
    }

    @Test
    void etat_du_service_ia() {
        var admin = admin();
        FakeAi.reply(200, "{\"status\":\"ok\",\"modelVersion\":\"modele-9\"}");
        var up = get("/api/admin/services", admin.token()).json();
        assertThat(up.path("aiAvailable").asBoolean()).isTrue();
        assertThat(up.path("modelVersion").asString()).isEqualTo("modele-9");
        FakeAi.reply(503, "{}");
        var down = get("/api/admin/services", admin.token());
        assertThat(down.status()).isEqualTo(200);
        assertThat(down.json().path("aiAvailable").asBoolean()).isFalse();
    }
}
