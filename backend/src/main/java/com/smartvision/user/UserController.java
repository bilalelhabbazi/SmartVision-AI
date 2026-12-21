package com.smartvision.user;

import com.smartvision.auth.AuthController;
import com.smartvision.auth.CurrentUser;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Pattern;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/users/me")
class UserController {
    record UpdateRequest(
            @Pattern(regexp = AuthController.USERNAME, message = AuthController.USERNAME_MESSAGE) String username) {
    }

    private final UserService service;
    private final AuthController auth;

    UserController(UserService service, AuthController auth) {
        this.service = service;
        this.auth = auth;
    }

    @GetMapping
    UserDto me(@AuthenticationPrincipal CurrentUser user) {
        return service.get(user.id());
    }

    @PatchMapping
    UserDto update(@AuthenticationPrincipal CurrentUser user, @Valid @RequestBody UpdateRequest body) {
        return service.rename(user.id(), body.username());
    }

    @DeleteMapping
    ResponseEntity<Void> delete(@AuthenticationPrincipal CurrentUser user) {
        service.delete(user.id());
        return ResponseEntity.noContent().header(HttpHeaders.SET_COOKIE, auth.clearedCookie()).build();
    }

    @GetMapping("/preferences")
    PreferencesDto preferences(@AuthenticationPrincipal CurrentUser user) {
        return service.preferences(user.id());
    }

    @PutMapping("/preferences")
    PreferencesDto savePreferences(@AuthenticationPrincipal CurrentUser user,
                                   @Valid @RequestBody PreferencesDto body) {
        return service.savePreferences(user.id(), body);
    }
}
