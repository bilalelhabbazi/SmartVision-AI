package com.smartvision.session;

public enum SessionStatus {
    CREEE, EN_COURS, TERMINEE, ECHEC;

    public boolean isFinal() {
        return this == TERMINEE || this == ECHEC;
    }
}
