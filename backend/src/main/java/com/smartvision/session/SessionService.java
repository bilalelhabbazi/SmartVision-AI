package com.smartvision.session;

import com.smartvision.ai.AiClient;
import com.smartvision.ai.ImageResult;
import com.smartvision.ai.VideoJob;
import com.smartvision.auth.TokenService;
import com.smartvision.common.ApiException;
import com.smartvision.common.ErrorBody;
import com.smartvision.config.AppProperties;
import com.smartvision.media.MediaFile;
import com.smartvision.media.MediaFileRepository;
import com.smartvision.media.MediaKind;
import com.smartvision.media.MediaStorage;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

/**
 * Cycle de vie d'une session. Aucune transaction n'est ouverte pendant un appel au
 * service IA, afin de ne pas bloquer une connexion à la base.
 */
@Service
public class SessionService {
    record Created(SessionDto session, String streamTicket) {
    }

    record History(List<SessionDto> items, long total) {
    }

    record StoredMedia(Path path, String mimeType) {
    }

    /** Délai avant de conclure qu'une vidéo inconnue du service IA est perdue. */
    private static final Duration LOST_AFTER = Duration.ofMinutes(2);
    private static final Logger log = LoggerFactory.getLogger(SessionService.class);

    private final SessionRepository sessions;
    private final DetectionRepository detections;
    private final AlertRepository alerts;
    private final ResultService results;
    private final MediaFileRepository media;
    private final MediaStorage storage;
    private final AiClient ai;
    private final TokenService tokens;
    private final AppProperties props;

    SessionService(SessionRepository sessions, DetectionRepository detections, AlertRepository alerts,
                   ResultService results, MediaFileRepository media, MediaStorage storage, AiClient ai,
                   TokenService tokens, AppProperties props) {
        this.sessions = sessions;
        this.detections = detections;
        this.alerts = alerts;
        this.results = results;
        this.media = media;
        this.storage = storage;
        this.ai = ai;
        this.tokens = tokens;
        this.props = props;
    }

    Created create(UUID userId, AnalysisType type) {
        AnalysisSession session = sessions.save(new AnalysisSession(userId, type));
        return new Created(session.toDto(), type == AnalysisType.LIVE ? tokens.streamTicket(session.getId()) : null);
    }

    /** Nouveau ticket pour reprendre le direct après une coupure : chaque ticket ne sert qu'une fois. */
    String streamTicket(UUID userId, UUID id) {
        AnalysisSession session = find(userId, id);
        if (session.getAnalysisType() != AnalysisType.LIVE) {
            throw new ApiException(409, "WRONG_TYPE", "Seule une session en direct reçoit un ticket.");
        }
        if (session.getStatus().isFinal()) {
            throw new ApiException(409, "SESSION_CLOSED", "Cette session est terminée. Démarrez-en une nouvelle.");
        }
        return tokens.streamTicket(id);
    }

    History history(UUID userId, int page, int size) {
        var found = sessions.findByUserIdOrderByStartedAtDesc(userId, PageRequest.of(page, size));
        return new History(found.map(AnalysisSession::toDto).getContent(), found.getTotalElements());
    }

    SessionDetailDto detail(UUID userId, UUID id) {
        AnalysisSession session = find(userId, id);
        if (session.getAnalysisType() == AnalysisType.VIDEO && session.getStatus() == SessionStatus.EN_COURS) {
            syncVideo(session);
            session = find(userId, id);
        }
        var found = detections.findBySessionId(id).stream()
                .sorted(Comparator.comparing(Detection::getRiskLevel).thenComparing(Detection::getRiskScore).reversed())
                .map(Detection::toDto).toList();
        return new SessionDetailDto(session.toDto(), session.getImageWidth(), session.getImageHeight(), found,
                alerts.findBySession(id).stream().map(Alert::toDto).toList());
    }

    void delete(UUID userId, UUID id) {
        find(userId, id);
        var file = media.findBySessionId(id);
        sessions.deleteWithData(id);
        file.ifPresent(m -> storage.delete(m.getFilePath()));
    }

    StoredMedia media(UUID userId, UUID id) {
        find(userId, id);
        return media.findBySessionId(id)
                .map(m -> new StoredMedia(storage.resolve(m.getFilePath()), m.getFileType()))
                .filter(m -> m.path().toFile().isFile())
                .orElseThrow(() -> new ApiException(404, "NOT_FOUND", "Le fichier de cette session n'existe plus."));
    }

    /** Contrôle le fichier, le range, puis lance l'analyse. */
    SessionDetailDto upload(UUID userId, UUID id, MultipartFile file) {
        AnalysisSession session = find(userId, id);
        AnalysisType type = session.getAnalysisType();
        if (type == AnalysisType.LIVE) {
            throw new ApiException(409, "WRONG_TYPE", "Une session en direct n'accepte pas de fichier.");
        }
        MediaKind kind = check(file, type);
        if (sessions.move(id, SessionStatus.CREEE, SessionStatus.EN_COURS, Instant.now()) == 0) {
            throw new ApiException(409, "ALREADY_UPLOADED", "Un fichier a déjà été envoyé pour cette session.");
        }
        String stored = null;
        try {
            stored = storage.store(file, kind);
            media.save(new MediaFile(id, stored, kind.mimeType, file.getSize(),
                    Instant.now().plus(props.mediaRetention())));
            if (type == AnalysisType.IMAGE) {
                results.apply(id, toPayload(ai.detect(storage.resolve(stored))));
            } else {
                ai.submitVideo(id, storage.resolve(stored));
            }
        } catch (RuntimeException e) {
            undo(id, stored, e);
            throw e;
        }
        return detail(userId, id);
    }

    /** Fichier refusé : échec définitif. Panne : la session redevient disponible pour un nouvel essai. */
    private void undo(UUID id, String stored, RuntimeException cause) {
        media.deleteBySession(id);
        if (stored != null) {
            storage.delete(stored);
        }
        if (cause instanceof ApiException e && e.status() < 500) {
            if (sessions.existsById(id)) {
                results.apply(id, failure(e.code(), e.getMessage()));
            }
        } else {
            sessions.move(id, SessionStatus.EN_COURS, SessionStatus.CREEE, Instant.now());
        }
    }

    private MediaKind check(MultipartFile file, AnalysisType type) {
        if (file.isEmpty()) {
            throw new ApiException(400, "EMPTY_FILE", "Le fichier est vide.");
        }
        boolean video = type == AnalysisType.VIDEO;
        byte[] header;
        try (InputStream in = file.getInputStream()) {
            header = in.readNBytes(MediaKind.HEADER_SIZE);
        } catch (IOException e) {
            throw new ApiException(400, "INVALID_REQUEST", "Le fichier n'a pas pu être lu.");
        }
        MediaKind kind = MediaKind.detect(header).filter(k -> k.video == video)
                .orElseThrow(() -> new ApiException(415, "UNSUPPORTED_MEDIA", video
                        ? "Format non pris en charge. Utilisez une vidéo MP4 ou WebM."
                        : "Format non pris en charge. Utilisez une image JPEG ou PNG."));
        var limit = video ? props.maxVideoSize() : props.maxImageSize();
        if (file.getSize() > limit.toBytes()) {
            throw new ApiException(413, "FILE_TOO_LARGE",
                    "Fichier trop volumineux : " + limit.toMegabytes() + " Mo au maximum.");
        }
        return kind;
    }

    /**
     * Demande la progression au service IA. Rattrape aussi un résultat dont l'envoi a échoué,
     * et une vidéo perdue par un redémarrage du service IA.
     */
    void syncVideo(AnalysisSession session) {
        UUID id = session.getId();
        try {
            var job = ai.videoJob(id);
            if (job.isPresent()) {
                if (!"EN_ATTENTE".equals(job.get().status())) {
                    results.apply(id, toPayload(job.get()));
                }
            } else if (session.getUpdatedAt().isBefore(Instant.now().minus(LOST_AFTER))) {
                interrupted(id);
            }
        } catch (ApiException e) {
            log.warn("Progression de la vidéo {} indisponible : {}", id, e.code());
        }
    }

    void interrupted(UUID id) {
        results.apply(id, failure("INTERRUPTED", "L'analyse a été interrompue. Envoyez à nouveau le fichier."));
    }

    private AnalysisSession find(UUID userId, UUID id) {
        return sessions.findByIdAndUserId(id, userId).orElseThrow(ApiException::sessionNotFound);
    }

    private static ResultPayload toPayload(ImageResult r) {
        return new ResultPayload(SessionStatus.TERMINEE, 100, r.modelVersion(), r.inferenceMs(), r.imageWidth(),
                r.imageHeight(), r.detections(), r.alert() == null ? List.of() : List.of(r.alert()), null);
    }

    private static ResultPayload toPayload(VideoJob j) {
        return new ResultPayload(SessionStatus.valueOf(j.status()), j.progress(), j.modelVersion(), j.avgLatencyMs(),
                j.imageWidth(), j.imageHeight(), j.detections(), j.alerts(), j.error());
    }

    private static ResultPayload failure(String code, String message) {
        return new ResultPayload(SessionStatus.ECHEC, 100, null, null, null, null, null, null,
                new ErrorBody(code, message));
    }
}
