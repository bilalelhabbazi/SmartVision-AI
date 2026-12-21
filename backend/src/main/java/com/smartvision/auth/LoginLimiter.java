package com.smartvision.auth;

import com.smartvision.common.ApiException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.HashMap;
import java.util.Map;
import org.springframework.stereotype.Component;

/**
 * Cinq échecs de connexion au maximum par e-mail et par période de 15 minutes (§ 10.3).
 * Compteurs en mémoire : suffisant tant qu'une seule instance du backend tourne.
 */
@Component
class LoginLimiter {
    static final int MAX_FAILURES = 5;
    static final Duration WINDOW = Duration.ofMinutes(15);
    private static final int CLEANUP_ABOVE = 10_000;

    private final Clock clock;
    private final Map<String, ArrayDeque<Instant>> attempts = new HashMap<>();

    LoginLimiter() {
        this(Clock.systemUTC());
    }

    LoginLimiter(Clock clock) {
        this.clock = clock;
    }

    /** Compte la tentative d'avance, pour que des essais simultanés ne dépassent pas la limite. */
    synchronized void attempt(String email) {
        Instant limit = clock.instant().minus(WINDOW);
        if (attempts.size() > CLEANUP_ABOVE) {
            attempts.values().removeIf(q -> q.peekLast().isBefore(limit));
        }
        var queue = attempts.computeIfAbsent(email, e -> new ArrayDeque<>());
        while (!queue.isEmpty() && !queue.peekFirst().isAfter(limit)) {
            queue.removeFirst();
        }
        if (queue.size() >= MAX_FAILURES) {
            throw new ApiException(429, "TOO_MANY_ATTEMPTS",
                    "Trop de tentatives de connexion. Réessayez dans 15 minutes.");
        }
        queue.addLast(clock.instant());
    }

    synchronized void success(String email) {
        attempts.remove(email);
    }
}
