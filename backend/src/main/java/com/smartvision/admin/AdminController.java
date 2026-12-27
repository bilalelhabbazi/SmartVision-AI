package com.smartvision.admin;

import com.smartvision.auth.CurrentUser;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.UUID;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Réservé au rôle ADMIN (SecurityConfig). Aucune route ne donne accès aux analyses ou aux médias d'un compte. */
@RestController
@RequestMapping("/api/admin")
class AdminController {
    record UpdateRequest(@NotNull(message = "Indiquez si le compte est actif.") Boolean enabled) {
    }

    private final AdminService service;
    private final StatsService stats;

    AdminController(AdminService service, StatsService stats) {
        this.service = service;
        this.stats = stats;
    }

    @GetMapping("/users")
    AdminService.Accounts users(@RequestParam(defaultValue = "") @Size(max = 254) String search,
                                @RequestParam(defaultValue = "0") @Min(0) @Max(100_000) int page,
                                @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size) {
        return service.accounts(search, page, size);
    }

    @PatchMapping("/users/{id}")
    AdminService.Account update(@AuthenticationPrincipal CurrentUser admin, @PathVariable UUID id,
                                @Valid @RequestBody UpdateRequest body) {
        return service.setEnabled(admin.id(), id, body.enabled());
    }

    @GetMapping("/stats")
    StatsService.Stats stats(@RequestParam(defaultValue = "30") @Min(1) @Max(365) int days) {
        return stats.compute(days);
    }

    @GetMapping("/services")
    AdminService.Services services() {
        return service.services();
    }
}
