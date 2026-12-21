package com.smartvision.user;

import com.smartvision.session.RiskLevel;
import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

public record PreferencesDto(
        @NotNull(message = "La langue est obligatoire.")
        @Pattern(regexp = "[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8}){0,3}", message = "La langue est invalide. Exemple : fr-FR.")
        String language,
        @NotNull(message = "Le débit de la voix est obligatoire.")
        @DecimalMin(value = "0.5", message = "Le débit de la voix doit être compris entre 0,5 et 2.")
        @DecimalMax(value = "2", message = "Le débit de la voix doit être compris entre 0,5 et 2.")
        Double speechRate,
        @NotNull(message = "Le volume est obligatoire.")
        @DecimalMin(value = "0", message = "Le volume doit être compris entre 0 et 1.")
        @DecimalMax(value = "1", message = "Le volume doit être compris entre 0 et 1.")
        Double volume,
        @NotNull(message = "Indiquez si les alertes sont activées.") Boolean alertsEnabled,
        @NotNull(message = "Indiquez si la vibration est activée.") Boolean vibrationEnabled,
        @NotNull(message = "Le niveau minimal d'alerte est obligatoire.") RiskLevel minAlertLevel) {

    static final PreferencesDto DEFAULT = new PreferencesDto("fr-FR", 1.0, 1.0, true, true, RiskLevel.MOYEN);
}
