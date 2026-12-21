package com.smartvision.user;

import com.smartvision.session.RiskLevel;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "user_preferences")
public class UserPreferences {
    @Id
    private UUID userId;
    private String language;
    private double speechRate;
    private double volume;
    private boolean alertsEnabled;
    private boolean vibrationEnabled;
    @Enumerated(EnumType.STRING)
    private RiskLevel minAlertLevel;

    protected UserPreferences() {
    }

    UserPreferences(UUID userId, PreferencesDto p) {
        this.userId = userId;
        this.language = p.language();
        this.speechRate = p.speechRate();
        this.volume = p.volume();
        this.alertsEnabled = p.alertsEnabled();
        this.vibrationEnabled = p.vibrationEnabled();
        this.minAlertLevel = p.minAlertLevel();
    }

    PreferencesDto toDto() {
        return new PreferencesDto(language, speechRate, volume, alertsEnabled, vibrationEnabled, minAlertLevel);
    }
}
