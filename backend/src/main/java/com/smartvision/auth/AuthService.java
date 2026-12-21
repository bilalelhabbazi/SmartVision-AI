package com.smartvision.auth;

import com.smartvision.common.ApiException;
import com.smartvision.config.AppProperties;
import com.smartvision.user.User;
import com.smartvision.user.UserDto;
import com.smartvision.user.UserRepository;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Locale;
import java.util.UUID;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;

@Service
class AuthService {
    record Tokens(String access, String refresh) {
    }

    /** Deux onglets peuvent renouveler en même temps : ce n'est pas un vol de jeton. */
    private static final Duration REUSE_GRACE = Duration.ofSeconds(10);
    private static final int BCRYPT_MAX_BYTES = 72;

    private final UserRepository users;
    private final RefreshTokenRepository refreshTokens;
    private final TokenService tokens;
    private final PasswordEncoder encoder;
    private final LoginLimiter limiter;
    private final AppProperties props;
    private final SecureRandom random = new SecureRandom();
    private final String dummyHash;

    AuthService(UserRepository users, RefreshTokenRepository refreshTokens, TokenService tokens,
                PasswordEncoder encoder, LoginLimiter limiter, AppProperties props) {
        this.users = users;
        this.refreshTokens = refreshTokens;
        this.tokens = tokens;
        this.encoder = encoder;
        this.limiter = limiter;
        this.props = props;
        this.dummyHash = encoder.encode(UUID.randomUUID().toString());
    }

    UserDto register(String username, String rawEmail, String password) {
        if (password.getBytes(StandardCharsets.UTF_8).length > BCRYPT_MAX_BYTES) {
            throw new ApiException(400, "INVALID_REQUEST", "Le mot de passe est trop long.");
        }
        String email = normalize(rawEmail);
        if (users.existsByEmail(email)) {
            throw emailTaken();
        }
        try {
            return UserDto.of(users.saveAndFlush(new User(username.strip(), email, encoder.encode(password))));
        } catch (DataIntegrityViolationException e) {   // deux inscriptions au même instant
            throw emailTaken();
        }
    }

    Tokens login(String rawEmail, String password) {
        String email = normalize(rawEmail);
        limiter.attempt(email);
        User user = users.findByEmail(email).orElse(null);
        // Même durée de calcul si l'e-mail est inconnu : la réponse ne révèle pas les comptes
        boolean matches = encoder.matches(password, user == null ? dummyHash : user.getPasswordHash());
        if (user == null || !matches || !user.isEnabled()) {
            throw new ApiException(401, "BAD_CREDENTIALS", "E-mail ou mot de passe incorrect.");
        }
        limiter.success(email);
        return issue(user.getId());
    }

    /** Chaque renouvellement remplace le jeton. Un ancien jeton réutilisé ferme toutes les connexions. */
    Tokens refresh(String refreshToken) {
        if (refreshToken == null) {
            throw expired();
        }
        String hash = hash(refreshToken);
        Instant now = Instant.now();
        RefreshToken stored = refreshTokens.findByTokenHash(hash).orElseThrow(AuthService::expired);
        if (stored.getExpiresAt().isBefore(now)) {
            throw expired();
        }
        if (refreshTokens.revoke(hash, now) == 0) {
            if (stored.getRevokedAt() != null && stored.getRevokedAt().isBefore(now.minus(REUSE_GRACE))) {
                refreshTokens.revokeAll(stored.getUserId(), now);
            }
            throw expired();
        }
        if (!users.findById(stored.getUserId()).map(User::isEnabled).orElse(false)) {
            throw expired();
        }
        return issue(stored.getUserId());
    }

    void logout(String refreshToken) {
        if (refreshToken != null) {
            refreshTokens.revoke(hash(refreshToken), Instant.now());
        }
    }

    private Tokens issue(UUID userId) {
        byte[] bytes = new byte[32];
        random.nextBytes(bytes);
        String refresh = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
        Instant now = Instant.now();
        refreshTokens.save(new RefreshToken(userId, hash(refresh), now, now.plus(props.refreshTokenTtl())));
        return new Tokens(tokens.accessToken(userId), refresh);
    }

    private static String normalize(String email) {
        return email.strip().toLowerCase(Locale.ROOT);
    }

    static String hash(String token) {
        try {
            return HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256").digest(token.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private static ApiException emailTaken() {
        return new ApiException(409, "EMAIL_TAKEN", "Un compte existe déjà avec cet e-mail.");
    }

    private static ApiException expired() {
        return new ApiException(401, "SESSION_EXPIRED", "Votre session a expiré. Connectez-vous à nouveau.");
    }
}
