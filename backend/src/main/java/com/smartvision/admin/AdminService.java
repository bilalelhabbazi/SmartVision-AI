package com.smartvision.admin;

import com.smartvision.ai.AiClient;
import com.smartvision.auth.RefreshTokenRepository;
import com.smartvision.common.ApiException;
import com.smartvision.user.Role;
import com.smartvision.user.User;
import com.smartvision.user.UserRepository;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class AdminService {
    /** Rien sur l'activité du compte : les statistiques restent anonymes (cahier des charges, § 3). */
    record Account(UUID id, String username, String email, Role role, boolean enabled, Instant createdAt) {
        static Account of(User u) {
            return new Account(u.getId(), u.getUsername(), u.getEmail(), u.getRole(), u.isEnabled(), u.getCreatedAt());
        }
    }

    record Accounts(List<Account> items, long total) {
    }

    /** Le backend et la base répondent, sinon cette réponse n'existerait pas. */
    record Services(boolean aiAvailable, String modelVersion) {
    }

    private final UserRepository users;
    private final RefreshTokenRepository refreshTokens;
    private final AiClient ai;

    AdminService(UserRepository users, RefreshTokenRepository refreshTokens, AiClient ai) {
        this.users = users;
        this.refreshTokens = refreshTokens;
        this.ai = ai;
    }

    Accounts accounts(String search, int page, int size) {
        var found = users.search(search.strip(), PageRequest.of(page, size));
        return new Accounts(found.map(Account::of).getContent(), found.getTotalElements());
    }

    @Transactional
    Account setEnabled(UUID adminId, UUID id, boolean enabled) {
        User user = users.findById(id)
                .orElseThrow(() -> new ApiException(404, "NOT_FOUND", "Ce compte n'existe pas."));
        // Évite de se bloquer soi-même, ou qu'un compte volé écarte les autres administrateurs
        if (user.getRole() == Role.ADMIN) {
            throw new ApiException(409, "ADMIN_ACCOUNT", id.equals(adminId)
                    ? "Vous ne pouvez pas désactiver votre propre compte."
                    : "Le compte d'un administrateur ne peut pas être modifié ici.");
        }
        user.setEnabled(enabled);
        if (!enabled) {
            refreshTokens.revokeAll(id, Instant.now());     // réactiver ne rouvre pas les anciennes connexions
        }
        return Account.of(user);
    }

    Services services() {
        String version = ai.modelVersion();
        return new Services(version != null, version);
    }
}
