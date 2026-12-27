package com.smartvision.ai;

import com.smartvision.common.ApiException;
import com.smartvision.common.ErrorBody;
import com.smartvision.config.AppProperties;
import java.net.http.HttpClient;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Supplier;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

/** Appels au service IA (docs/api/ai-service.openapi.yaml). */
@Component
public class AiClient {
    private static final Logger log = LoggerFactory.getLogger(AiClient.class);

    private final RestClient uploads;
    private final RestClient queries;

    AiClient(AppProperties props) {
        // HTTP/1.1 imposé : Uvicorn ne gère pas la proposition HTTP/2 du client Java
        var http = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(3)).build();
        this.uploads = client(http, props.aiServiceUrl(), Duration.ofSeconds(60));
        this.queries = client(http, props.aiServiceUrl(), Duration.ofSeconds(3));
    }

    private static RestClient client(HttpClient http, String url, Duration timeout) {
        var factory = new JdkClientHttpRequestFactory(http);
        factory.setReadTimeout(timeout);
        return RestClient.builder().baseUrl(url).requestFactory(factory).build();
    }

    public ImageResult detect(Path image) {
        MultiValueMap<String, Object> form = new LinkedMultiValueMap<>();
        form.add("file", new FileSystemResource(image));
        return call(() -> uploads.post().uri("/detect").contentType(MediaType.MULTIPART_FORM_DATA)
                .body(form).retrieve().body(ImageResult.class));
    }

    public void submitVideo(UUID sessionId, Path video) {
        MultiValueMap<String, Object> form = new LinkedMultiValueMap<>();
        form.add("sessionId", sessionId.toString());
        form.add("file", new FileSystemResource(video));
        call(() -> uploads.post().uri("/videos").contentType(MediaType.MULTIPART_FORM_DATA)
                .body(form).retrieve().toBodilessEntity());
    }

    /** Vide si le service IA ne connaît pas cette vidéo, par exemple après son redémarrage. */
    public Optional<VideoJob> videoJob(UUID sessionId) {
        try {
            return Optional.ofNullable(call(() ->
                    queries.get().uri("/videos/{id}", sessionId).retrieve().body(VideoJob.class)));
        } catch (ApiException e) {
            if (e.status() == 404) {
                return Optional.empty();
            }
            throw e;
        }
    }

    private record Health(String modelVersion) {
    }

    /** Version du modèle chargé, ou null si le service IA ne répond pas ou n'a pas de modèle. */
    public String modelVersion() {
        try {
            Health health = queries.get().uri("/health").retrieve().body(Health.class);
            return health == null ? null : health.modelVersion();
        } catch (RestClientException e) {
            return null;
        }
    }

    /** Refus du service IA (4xx, file pleine) : message transmis. Toute autre panne : 503. */
    private static <T> T call(Supplier<T> request) {
        try {
            return request.get();
        } catch (RestClientResponseException e) {
            ErrorBody body = body(e);
            int status = e.getStatusCode().value();
            boolean explained = body != null && body.code() != null && body.message() != null;
            if (explained && (status < 500 || status == 503)) {
                throw new ApiException(status, body.code(), body.message());
            }
            log.error("Réponse inattendue du service IA : {}", status);
        } catch (RestClientException e) {
            log.error("Service IA injoignable", e);
        }
        throw new ApiException(503, "AI_UNAVAILABLE",
                "L'analyse est momentanément indisponible. Réessayez dans un instant.");
    }

    private static ErrorBody body(RestClientResponseException e) {
        try {
            return e.getResponseBodyAs(ErrorBody.class);
        } catch (RuntimeException unreadable) {
            return null;
        }
    }
}
