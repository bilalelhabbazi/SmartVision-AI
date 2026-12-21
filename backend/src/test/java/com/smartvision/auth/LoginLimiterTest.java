package com.smartvision.auth;

import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.smartvision.common.ApiException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class LoginLimiterTest {
    private Instant now = Instant.parse("2026-12-21T10:00:00Z");
    private final LoginLimiter limiter = new LoginLimiter(new Clock() {
        @Override public ZoneId getZone() { return ZoneOffset.UTC; }
        @Override public Clock withZone(ZoneId zone) { return this; }
        @Override public Instant instant() { return now; }
    });

    private void fail(int times) {
        for (int i = 0; i < times; i++) {
            limiter.attempt("a");
        }
    }

    @Test
    void debloque_apres_15_minutes_et_ne_touche_pas_les_autres() {
        fail(5);
        assertThatThrownBy(() -> limiter.attempt("a")).isInstanceOf(ApiException.class);
        assertThatCode(() -> limiter.attempt("b")).doesNotThrowAnyException();
        now = now.plus(Duration.ofMinutes(14));
        assertThatThrownBy(() -> limiter.attempt("a")).isInstanceOf(ApiException.class);
        now = now.plus(Duration.ofMinutes(1));
        assertThatCode(() -> limiter.attempt("a")).doesNotThrowAnyException();
    }

    @Test
    void une_connexion_reussie_remet_a_zero() {
        fail(4);
        limiter.success("a");
        assertThatCode(() -> fail(5)).doesNotThrowAnyException();
    }
}
