package com.smartvision.auth;

import com.nimbusds.jose.jwk.source.ImmutableSecret;
import com.smartvision.config.AppProperties;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;
import org.springframework.stereotype.Service;

/**
 * Jetons signés (HS256). Deux clés distinctes : un ticket de flux ne peut pas servir de
 * jeton d'accès, et le service IA ne connaît que la clé des tickets.
 */
@Service
public class TokenService {
    private final AppProperties props;
    private final JwtEncoder accessEncoder;
    private final JwtEncoder ticketEncoder;

    TokenService(AppProperties props) {
        this.props = props;
        this.accessEncoder = new NimbusJwtEncoder(new ImmutableSecret<>(key(props.jwtSecret())));
        this.ticketEncoder = new NimbusJwtEncoder(new ImmutableSecret<>(key(props.streamTicketSecret())));
    }

    public static SecretKey key(String secret) {
        return new SecretKeySpec(secret.getBytes(StandardCharsets.UTF_8), "HmacSHA256");
    }

    public String accessToken(UUID userId) {
        return encode(accessEncoder, userId, "api", props.accessTokenTtl());
    }

    /** Ticket à usage unique : le service IA retient les « jti » déjà vus jusqu'à leur expiration. */
    public String streamTicket(UUID sessionId) {
        return encode(ticketEncoder, sessionId, "stream", props.streamTicketTtl());
    }

    private static String encode(JwtEncoder encoder, UUID subject, String audience, Duration ttl) {
        Instant now = Instant.now();
        var claims = JwtClaimsSet.builder()
                .id(UUID.randomUUID().toString())
                .subject(subject.toString())
                .audience(List.of(audience))
                .issuedAt(now)
                .expiresAt(now.plus(ttl))
                .build();
        return encoder.encode(JwtEncoderParameters.from(JwsHeader.with(MacAlgorithm.HS256).build(), claims))
                .getTokenValue();
    }
}
