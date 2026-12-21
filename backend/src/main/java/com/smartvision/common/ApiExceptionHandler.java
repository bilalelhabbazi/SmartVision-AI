package com.smartvision.common;

import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.AuthenticationException;
import org.springframework.web.ErrorResponse;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.multipart.MaxUploadSizeExceededException;
import org.springframework.web.multipart.MultipartException;

@RestControllerAdvice
public class ApiExceptionHandler {
    private static final Logger log = LoggerFactory.getLogger(ApiExceptionHandler.class);

    private static final Map<Integer, ErrorBody> BY_STATUS = Map.of(
            400, new ErrorBody("INVALID_REQUEST", "La requête est incomplète ou invalide."),
            404, new ErrorBody("NOT_FOUND", "Cette adresse n'existe pas."),
            405, new ErrorBody("METHOD_NOT_ALLOWED", "Cette action n'est pas possible à cette adresse."),
            406, new ErrorBody("NOT_ACCEPTABLE", "Le format de réponse demandé n'est pas disponible."),
            415, new ErrorBody("UNSUPPORTED_MEDIA", "Le format de la requête n'est pas pris en charge."));

    @ExceptionHandler(ApiException.class)
    ResponseEntity<ErrorBody> expected(ApiException e) {
        return ResponseEntity.status(e.status()).body(new ErrorBody(e.code(), e.getMessage()));
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ErrorBody> invalidField(MethodArgumentNotValidException e) {
        var error = e.getBindingResult().getFieldError();
        String message = error == null ? BY_STATUS.get(400).message() : error.getDefaultMessage();
        return ResponseEntity.badRequest().body(new ErrorBody("INVALID_REQUEST", message));
    }

    @ExceptionHandler(MaxUploadSizeExceededException.class)
    ResponseEntity<ErrorBody> tooLarge(MaxUploadSizeExceededException e) {
        return ResponseEntity.status(413).body(new ErrorBody("FILE_TOO_LARGE", "Le fichier dépasse 100 Mo."));
    }

    @ExceptionHandler({HttpMessageNotReadableException.class, MethodArgumentTypeMismatchException.class,
            MultipartException.class})
    ResponseEntity<ErrorBody> unreadable(Exception e) {
        return ResponseEntity.badRequest().body(BY_STATUS.get(400));
    }

    /** Laisse Spring Security répondre 401 ou 403. */
    @ExceptionHandler({AccessDeniedException.class, AuthenticationException.class})
    void security(RuntimeException e) {
        throw e;
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ErrorBody> other(Exception e) {
        if (e instanceof ErrorResponse known && known.getStatusCode().is4xxClientError()) {
            int status = known.getStatusCode().value();
            return ResponseEntity.status(status).body(BY_STATUS.getOrDefault(status, BY_STATUS.get(400)));
        }
        log.error("Erreur inattendue", e);
        return ResponseEntity.internalServerError()
                .body(new ErrorBody("INTERNAL_ERROR", "Une erreur est survenue. Réessayez dans un instant."));
    }
}
