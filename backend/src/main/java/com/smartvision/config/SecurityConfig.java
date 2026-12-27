package com.smartvision.config;

import com.smartvision.auth.CurrentUser;
import com.smartvision.auth.TokenService;
import com.smartvision.common.ErrorBody;
import com.smartvision.user.User;
import com.smartvision.user.UserRepository;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.List;
import java.util.UUID;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.core.convert.converter.Converter;
import org.springframework.http.MediaType;
import org.springframework.security.authentication.AbstractAuthenticationToken;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.authorization.AuthorizationDecision;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.server.resource.InvalidBearerTokenException;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.AccessDeniedHandler;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
import tools.jackson.databind.json.JsonMapper;

@Configuration
public class SecurityConfig {
    private static final String INTERNAL_HEADER = "X-Internal-Key";

    private final AppProperties props;
    private final AuthenticationEntryPoint unauthorized;
    private final AccessDeniedHandler forbidden;

    SecurityConfig(AppProperties props, JsonMapper json) {
        this.props = props;
        this.unauthorized = (req, res, e) -> write(res, json, 401,
                new ErrorBody("UNAUTHORIZED", "Votre session a expiré. Connectez-vous à nouveau."));
        this.forbidden = (req, res, e) -> write(res, json, 403,
                new ErrorBody("FORBIDDEN", "Vous n'avez pas accès à cette action."));
    }

    /** Route réservée au service IA, protégée par une clé partagée. */
    @Bean
    @Order(1)
    SecurityFilterChain internal(HttpSecurity http) throws Exception {
        byte[] expected = props.internalApiKey().getBytes(StandardCharsets.UTF_8);
        return common(http.securityMatcher("/internal/**"))
                .authorizeHttpRequests(a -> a.anyRequest().access((auth, context) -> {
                    String given = context.getRequest().getHeader(INTERNAL_HEADER);
                    return new AuthorizationDecision(given != null
                            && MessageDigest.isEqual(expected, given.getBytes(StandardCharsets.UTF_8)));
                }))
                .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain api(HttpSecurity http, UserRepository users) throws Exception {
        return common(http)
                .cors(Customizer.withDefaults())
                .authorizeHttpRequests(a -> a
                        .requestMatchers("/api/auth/**", "/actuator/health", "/actuator/prometheus", "/error",
                                "/swagger-ui.html", "/swagger-ui/**", "/v3/api-docs/**").permitAll()
                        .requestMatchers("/api/admin/**").hasRole("ADMIN")
                        .anyRequest().authenticated())
                .oauth2ResourceServer(o -> o
                        .jwt(j -> j.jwtAuthenticationConverter(currentUser(users)))
                        .authenticationEntryPoint(unauthorized)
                        .accessDeniedHandler(forbidden))
                .build();
    }

    /** Sans session ni CSRF : les actions exigent un en-tête, et le cookie est SameSite=Strict. */
    private HttpSecurity common(HttpSecurity http) throws Exception {
        return http.csrf(AbstractHttpConfigurer::disable)
                .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .exceptionHandling(e -> e.authenticationEntryPoint(unauthorized).accessDeniedHandler(forbidden));
    }

    /** Relit le compte à chaque requête : une suppression ou une désactivation agit aussitôt. */
    private static Converter<Jwt, AbstractAuthenticationToken> currentUser(UserRepository users) {
        return jwt -> {
            User user = users.findById(UUID.fromString(jwt.getSubject())).filter(User::isEnabled)
                    .orElseThrow(() -> new InvalidBearerTokenException("Compte supprimé ou désactivé"));
            return UsernamePasswordAuthenticationToken.authenticated(
                    new CurrentUser(user.getId(), user.getRole()), jwt,
                    List.of(new SimpleGrantedAuthority("ROLE_" + user.getRole())));
        };
    }

    @Bean
    JwtDecoder jwtDecoder() {
        return NimbusJwtDecoder.withSecretKey(TokenService.key(props.jwtSecret()))
                .macAlgorithm(MacAlgorithm.HS256).build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        var cors = new CorsConfiguration();
        cors.setAllowedOrigins(props.corsOrigins());
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
        cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        cors.setAllowCredentials(true);
        var source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    private static void write(HttpServletResponse res, JsonMapper json, int status, ErrorBody body)
            throws IOException {
        res.setStatus(status);
        res.setContentType(MediaType.APPLICATION_JSON_VALUE);
        res.setCharacterEncoding("UTF-8");
        res.getWriter().write(json.writeValueAsString(body));
    }
}
