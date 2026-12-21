package com.smartvision.session;

import io.swagger.v3.oas.annotations.Hidden;
import jakarta.validation.Valid;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/** Appelé par le service IA uniquement (clé vérifiée dans SecurityConfig). */
@Hidden
@RestController
class InternalController {
    private final ResultService results;

    InternalController(ResultService results) {
        this.results = results;
    }

    @PostMapping("/internal/sessions/{id}/results")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void push(@PathVariable UUID id, @Valid @RequestBody ResultPayload body) {
        results.apply(id, body);
    }
}
