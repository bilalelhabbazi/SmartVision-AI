package com.smartvision.common;

/** Forme unique des erreurs (docs/api/schemas.yaml, Error). */
public record ErrorBody(String code, String message) {
}
