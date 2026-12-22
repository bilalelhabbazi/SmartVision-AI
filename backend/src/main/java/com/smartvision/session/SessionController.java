package com.smartvision.session;

import com.smartvision.auth.CurrentUser;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import java.util.UUID;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

@RestController
@RequestMapping("/api/sessions")
class SessionController {
    record CreateRequest(
            @NotNull(message = "Indiquez le type d'analyse : IMAGE, VIDEO ou LIVE.") AnalysisType type) {
    }

    private final SessionService service;

    SessionController(SessionService service) {
        this.service = service;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    SessionService.Created create(@AuthenticationPrincipal CurrentUser user, @Valid @RequestBody CreateRequest body) {
        return service.create(user.id(), body.type());
    }

    record TicketResponse(String streamTicket) {
    }

    @PostMapping("/{id}/ticket")
    TicketResponse ticket(@AuthenticationPrincipal CurrentUser user, @PathVariable UUID id) {
        return new TicketResponse(service.streamTicket(user.id(), id));
    }

    @GetMapping
    SessionService.History history(@AuthenticationPrincipal CurrentUser user,
                                   @RequestParam(defaultValue = "0") @Min(0) @Max(100_000) int page,
                                   @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size) {
        return service.history(user.id(), page, size);
    }

    @GetMapping("/{id}")
    SessionDetailDto detail(@AuthenticationPrincipal CurrentUser user, @PathVariable UUID id) {
        return service.detail(user.id(), id);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void delete(@AuthenticationPrincipal CurrentUser user, @PathVariable UUID id) {
        service.delete(user.id(), id);
    }

    /** 200 et le détail pour une image ; 202 et la session pour une vidéo. */
    @PostMapping(path = "/{id}/media", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    ResponseEntity<?> upload(@AuthenticationPrincipal CurrentUser user, @PathVariable UUID id,
                             @RequestPart("file") MultipartFile file) {
        SessionDetailDto detail = service.upload(user.id(), id, file);
        return detail.session().type() == AnalysisType.VIDEO
                ? ResponseEntity.accepted().body(detail.session())
                : ResponseEntity.ok(detail);
    }

    @GetMapping("/{id}/media")
    ResponseEntity<Resource> media(@AuthenticationPrincipal CurrentUser user, @PathVariable UUID id) {
        var media = service.media(user.id(), id);
        return ResponseEntity.ok().contentType(MediaType.parseMediaType(media.mimeType()))
                .cacheControl(CacheControl.noStore()).body(new FileSystemResource(media.path()));
    }
}
