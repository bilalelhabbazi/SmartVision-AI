package com.smartvision.session;

import com.smartvision.common.ApiException;
import java.util.Comparator;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Enregistre les résultats d'analyse, qu'ils viennent d'une image, d'une vidéo ou du direct. */
@Service
public class ResultService {
    private final SessionRepository sessions;
    private final DetectionRepository detections;
    private final AlertRepository alerts;

    ResultService(SessionRepository sessions, DetectionRepository detections, AlertRepository alerts) {
        this.sessions = sessions;
        this.detections = detections;
        this.alerts = alerts;
    }

    /**
     * Une ligne par objet suivi : un nouvel envoi du même objet remplace le précédent.
     * Une session terminée n'est plus modifiée, donc un envoi répété est sans effet.
     */
    @Transactional
    public void apply(UUID sessionId, ResultPayload result) {
        AnalysisSession session = sessions.lock(sessionId).orElseThrow(ApiException::sessionNotFound);
        if (session.getStatus().isFinal()) {
            return;
        }
        session.apply(result);

        var stored = detections.findBySessionId(sessionId);
        Map<Integer, Detection> byTrack = new HashMap<>();
        stored.stream().filter(d -> d.getTrackId() != null).forEach(d -> byTrack.put(d.getTrackId(), d));
        for (DetectionDto dto : result.detections()) {
            Detection known = dto.trackId() == null ? null : byTrack.get(dto.trackId());
            if (known != null) {
                known.update(dto);
                continue;
            }
            Detection created = detections.save(new Detection(sessionId, dto));
            stored.add(created);
            if (dto.trackId() != null) {
                byTrack.put(dto.trackId(), created);
            }
        }
        for (AlertDto dto : result.alerts()) {
            alerts.save(new Alert(sessionId, dto, dto.trackId() == null ? null : byTrack.get(dto.trackId())));
        }
        session.summarize(stored.size(),
                stored.stream().map(Detection::getRiskLevel).max(Comparator.naturalOrder()).orElse(null));
    }
}
