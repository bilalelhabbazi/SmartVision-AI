package com.smartvision;

import static org.assertj.core.api.Assertions.assertThat;

import com.smartvision.auth.TokenService;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.beans.factory.annotation.Autowired;

class AccountTest extends ApiTest {
    @Autowired
    TokenService tokens;

    @Test
    void inscription_connexion_et_profil() {
        var a = account();
        var me = get("/api/users/me", a.token());
        assertThat(me.status()).isEqualTo(200);
        assertThat(me.json().path("email").asString()).isEqualTo(a.email());
        assertThat(me.json().path("role").asString()).isEqualTo("USER");
        assertThat(me.json().has("passwordHash")).isFalse();
        assertThat(db.queryForObject("select password_hash from users where email = ?", String.class, a.email()))
                .startsWith("$2").doesNotContain("motdepasse1");
    }

    @Test
    void email_deja_pris_meme_avec_des_majuscules() {
        var a = account();
        var r = call("POST", "/api/auth/register", null, "{\"username\":\"Autre\",\"email\":\"%s\",\"password\":\"motdepasse2\"}"
                .formatted(a.email().toUpperCase()));
        assertThat(r.status()).isEqualTo(409);
        assertThat(login(a.email().toUpperCase(), "motdepasse1").status()).isEqualTo(200);
    }

    @ParameterizedTest
    @CsvSource({"ab,a@example.com,motdepasse1", "'   ',a@example.com,motdepasse1", "abc,pas-un-email,motdepasse1",
            "abc,a@example.com,court", "abc,a@example.com,éééééééééééééééééééééééééééééééééééééééé"})
    void inscription_invalide(String name, String email, String password) {
        var r = call("POST", "/api/auth/register", null,
                "{\"username\":\"%s\",\"email\":\"%s\",\"password\":\"%s\"}".formatted(name, email, password));
        assertThat(r.status()).isEqualTo(400);
        assertThat(r.code()).isEqualTo("INVALID_REQUEST");
        assertThat(r.json().path("message").asString()).isNotBlank();
    }

    @Test
    void impossible_de_choisir_son_role() {
        String email = UUID.randomUUID() + "@example.com";
        var r = call("POST", "/api/auth/register", null, ("{\"username\":\"Pirate\",\"email\":\"%s\","
                + "\"password\":\"motdepasse1\",\"role\":\"ADMIN\"}").formatted(email));
        assertThat(r.json().path("role").asString()).isEqualTo("USER");
    }

    @Test
    void cinq_echecs_puis_blocage_meme_avec_le_bon_mot_de_passe() {
        var a = account();
        for (int i = 0; i < 5; i++) {
            assertThat(login(a.email(), "mauvais").status()).isEqualTo(401);
        }
        assertThat(login(a.email(), "motdepasse1").status()).isEqualTo(429);
    }

    @Test
    void meme_reponse_pour_un_email_inconnu_et_un_mauvais_mot_de_passe() {
        var a = account();
        assertThat(login("inconnu@example.com", "motdepasse1").json()).isEqualTo(login(a.email(), "mauvais").json());
    }

    @Test
    void cookie_de_renouvellement_protege() {
        var a = account();
        String header = login(a.email(), "motdepasse1").raw().headers().firstValue("Set-Cookie").orElseThrow();
        assertThat(header).contains("HttpOnly", "Secure", "SameSite=Strict", "Path=/api/auth", "Max-Age=604800");
        assertThat(db.queryForObject("select count(*) from refresh_tokens where token_hash = ?", Integer.class,
                a.cookie())).isZero();
    }

    @Test
    void renouvellement_remplace_le_jeton() {
        var a = account();
        var first = cookieCall("/api/auth/refresh", a.cookie());
        assertThat(first.status()).isEqualTo(200);
        assertThat(get("/api/users/me", first.json().path("accessToken").asString()).status()).isEqualTo(200);
        assertThat(cookieCall("/api/auth/refresh", a.cookie()).status()).isEqualTo(401);
        // Réutilisation immédiate (deux onglets) : le nouveau jeton reste valable
        assertThat(cookieCall("/api/auth/refresh", cookie(first)).status()).isEqualTo(200);
    }

    @Test
    void jeton_vole_reutilise_plus_tard_ferme_toutes_les_connexions() {
        var a = account();
        var next = cookieCall("/api/auth/refresh", a.cookie());
        db.update("update refresh_tokens set revoked_at = now() - interval '1 minute' where revoked_at is not null");
        assertThat(cookieCall("/api/auth/refresh", a.cookie()).status()).isEqualTo(401);
        assertThat(cookieCall("/api/auth/refresh", cookie(next)).status()).isEqualTo(401);
    }

    @Test
    void deconnexion_revoque_le_jeton() {
        var a = account();
        var out = cookieCall("/api/auth/logout", a.cookie());
        assertThat(out.status()).isEqualTo(204);
        assertThat(out.raw().headers().firstValue("Set-Cookie").orElseThrow()).contains("Max-Age=0");
        assertThat(cookieCall("/api/auth/refresh", a.cookie()).status()).isEqualTo(401);
        assertThat(call("POST", "/api/auth/refresh", null, null).status()).isEqualTo(401);
    }

    @Test
    void acces_refuse_sans_jeton_valide() {
        assertThat(List.of(get("/api/users/me", null).status(), get("/api/sessions", null).status(),
                get("/api/users/me", "faux").status(), get("/adresse-inconnue", null).status()))
                .containsOnly(401);
        assertThat(get("/api/users/me", null).code()).isEqualTo("UNAUTHORIZED");
        // Un ticket de flux n'ouvre pas l'API
        assertThat(get("/api/users/me", tokens.streamTicket(UUID.randomUUID())).status()).isEqualTo(401);
    }

    @Test
    void compte_desactive_bloque_aussitot() {
        var a = account();
        db.update("update users set enabled = false where email = ?", a.email());
        assertThat(get("/api/users/me", a.token()).status()).isEqualTo(401);
        assertThat(login(a.email(), "motdepasse1").status()).isEqualTo(401);
        assertThat(cookieCall("/api/auth/refresh", a.cookie()).status()).isEqualTo(401);
    }

    @Test
    void modifier_son_nom() {
        var a = account();
        assertThat(call("PATCH", "/api/users/me", a.token(), "{\"username\":\" Nadia \"}").json()
                .path("username").asString()).isEqualTo("Nadia");
        assertThat(call("PATCH", "/api/users/me", a.token(), "{\"username\":\"x\"}").status()).isEqualTo(400);
        assertThat(call("PATCH", "/api/users/me", a.token(), "pas du json").status()).isEqualTo(400);
    }

    @Test
    void preferences_par_defaut_puis_modifiees() {
        var a = account();
        String path = "/api/users/me/preferences";
        var initial = get(path, a.token()).json();
        assertThat(initial.path("language").asString()).isEqualTo("fr-FR");
        assertThat(initial.path("minAlertLevel").asString()).isEqualTo("MOYEN");
        String body = """
                {"language":"ar-MA","speechRate":%s,"volume":0.5,"alertsEnabled":true,"vibrationEnabled":false,
                 "minAlertLevel":"ELEVE"}""";
        for (String rate : List.of("1.5", "0.5")) {       // création puis remplacement
            assertThat(call("PUT", path, a.token(), body.formatted(rate)).status()).isEqualTo(200);
        }
        var saved = get(path, a.token()).json();
        assertThat(saved.path("speechRate").asDouble()).isEqualTo(0.5);
        assertThat(saved.path("vibrationEnabled").asBoolean()).isFalse();
        assertThat(call("PUT", path, a.token(), body.formatted("3")).status()).isEqualTo(400);
        assertThat(call("PUT", path, a.token(), "{}").status()).isEqualTo(400);
    }

    @Test
    void supprimer_son_compte_efface_tout() throws Exception {
        var a = account();
        long before = storedFiles();
        String id = session(a, "IMAGE");
        FakeAi.reply(200, SessionTest.IMAGE_RESULT);
        assertThat(upload(a, id, JPEG).status()).isEqualTo(200);
        assertThat(storedFiles()).isEqualTo(before + 1);

        assertThat(call("DELETE", "/api/users/me", a.token(), null).status()).isEqualTo(204);
        assertThat(storedFiles()).isEqualTo(before);
        assertThat(db.queryForObject("select count(*) from detections where session_id = ?::uuid", Integer.class, id))
                .isZero();
        assertThat(get("/api/users/me", a.token()).status()).isEqualTo(401);
        assertThat(login(a.email(), "motdepasse1").status()).isEqualTo(401);
    }

    @Test
    void sante_publique_et_cors_limite() {
        assertThat(get("/actuator/health", null).json().path("status").asString()).isEqualTo("UP");
        var allowed = send(request("GET", "/api/users/me", null, null).header("Origin", "http://localhost:5173"));
        assertThat(allowed.raw().headers().firstValue("Access-Control-Allow-Origin")).contains("http://localhost:5173");
        var other = send(request("GET", "/api/users/me", null, null).header("Origin", "http://pirate.example"));
        assertThat(other.status()).isEqualTo(403);
    }
}
