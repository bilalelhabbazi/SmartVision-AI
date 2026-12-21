package com.smartvision.auth;

import com.smartvision.config.AppProperties;
import com.smartvision.user.UserDto;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.time.Duration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseCookie;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.CookieValue;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/auth")
public class AuthController {
    /** 3 à 50 caractères, sans compter les espaces du début et de la fin. */
    public static final String USERNAME = "\\s*\\S.{1,48}\\S\\s*";
    public static final String USERNAME_MESSAGE = "Le nom doit contenir entre 3 et 50 caractères.";
    private static final String COOKIE = "refresh_token";

    record RegisterRequest(
            @NotNull(message = USERNAME_MESSAGE) @Pattern(regexp = USERNAME, message = USERNAME_MESSAGE)
            String username,
            @NotBlank(message = "L'e-mail est obligatoire.") @Email(message = "L'e-mail n'est pas valide.")
            @Size(max = 254, message = "L'e-mail est trop long.")
            String email,
            @NotNull(message = "Le mot de passe est obligatoire.")
            @Size(min = 8, max = 72, message = "Le mot de passe doit contenir entre 8 et 72 caractères.")
            String password) {
    }

    record LoginRequest(
            @NotBlank(message = "L'e-mail est obligatoire.") @Size(max = 254, message = "L'e-mail est trop long.")
            String email,
            @NotNull(message = "Le mot de passe est obligatoire.") String password) {
    }

    record TokenResponse(String accessToken, long expiresIn) {
    }

    private final AuthService service;
    private final AppProperties props;

    AuthController(AuthService service, AppProperties props) {
        this.service = service;
        this.props = props;
    }

    @PostMapping("/register")
    @ResponseStatus(HttpStatus.CREATED)
    UserDto register(@Valid @RequestBody RegisterRequest body) {
        return service.register(body.username(), body.email(), body.password());
    }

    @PostMapping("/login")
    ResponseEntity<TokenResponse> login(@Valid @RequestBody LoginRequest body) {
        return respond(service.login(body.email(), body.password()));
    }

    @PostMapping("/refresh")
    ResponseEntity<TokenResponse> refresh(@CookieValue(name = COOKIE, required = false) String token) {
        return respond(service.refresh(token));
    }

    @PostMapping("/logout")
    ResponseEntity<Void> logout(@CookieValue(name = COOKIE, required = false) String token) {
        service.logout(token);
        return ResponseEntity.noContent().header(HttpHeaders.SET_COOKIE, clearedCookie()).build();
    }

    public String clearedCookie() {
        return cookie("", Duration.ZERO);
    }

    private ResponseEntity<TokenResponse> respond(AuthService.Tokens tokens) {
        return ResponseEntity.ok()
                .header(HttpHeaders.SET_COOKIE, cookie(tokens.refresh(), props.refreshTokenTtl()))
                .body(new TokenResponse(tokens.access(), props.accessTokenTtl().toSeconds()));
    }

    private String cookie(String value, Duration maxAge) {
        return ResponseCookie.from(COOKIE, value).httpOnly(true).secure(props.cookieSecure())
                .sameSite("Strict").path("/api/auth").maxAge(maxAge).build().toString();
    }
}
