package com.smartvision.session;

import com.smartvision.auth.RefreshTokenRepository;
import com.smartvision.config.AppProperties;
import com.smartvision.media.MediaFileRepository;
import com.smartvision.media.MediaStorage;
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.TimeUnit;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
class MaintenanceJobs {
    private static final Duration STALE_AFTER = Duration.ofMinutes(10);

    private final SessionRepository sessions;
    private final SessionService service;
    private final ResultService results;
    private final MediaFileRepository media;
    private final MediaStorage storage;
    private final RefreshTokenRepository refreshTokens;
    private final AppProperties props;

    MaintenanceJobs(SessionRepository sessions, SessionService service, ResultService results,
                    MediaFileRepository media, MediaStorage storage, RefreshTokenRepository refreshTokens,
                    AppProperties props) {
        this.sessions = sessions;
        this.service = service;
        this.results = results;
        this.media = media;
        this.storage = storage;
        this.refreshTokens = refreshTokens;
        this.props = props;
    }

    /** Aucune session ne reste « en cours » pour toujours après un arrêt brutal. */
    @Scheduled(initialDelay = 1, fixedDelay = 1, timeUnit = TimeUnit.MINUTES)
    void closeAbandonedSessions() {
        sessions.findByStatusAndAnalysisType(SessionStatus.EN_COURS, AnalysisType.VIDEO).forEach(service::syncVideo);
        for (var s : sessions.findByStatusAndUpdatedAtBefore(SessionStatus.EN_COURS, Instant.now().minus(STALE_AFTER))) {
            if (s.getAnalysisType() == AnalysisType.IMAGE) {
                service.interrupted(s.getId());
            } else if (s.getAnalysisType() == AnalysisType.LIVE) {
                results.apply(s.getId(), new ResultPayload(SessionStatus.TERMINEE, 100, null, null, null, null,
                        null, null, null));
            }
        }
    }

    /** Médias effacés après 30 jours (§ 10.4). L'historique, lui, est conservé. */
    @Scheduled(initialDelay = 1, fixedDelay = 360, timeUnit = TimeUnit.MINUTES)
    void purgeExpiredData() {
        Instant now = Instant.now();
        for (var file : media.findByExpiresAtBefore(now)) {
            storage.delete(file.getFilePath());
            media.delete(file);
        }
        storage.deleteOlderThan(now.minus(props.mediaRetention()));
        refreshTokens.deleteExpired(now);
    }
}
