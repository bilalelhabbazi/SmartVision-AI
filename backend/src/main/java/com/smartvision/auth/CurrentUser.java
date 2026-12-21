package com.smartvision.auth;

import com.smartvision.user.Role;
import java.util.UUID;

/** Utilisateur authentifié de la requête en cours. */
public record CurrentUser(UUID id, Role role) {
}
