package com.smartvision;

import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpRequest.BodyPublishers;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.Executors;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Vrai serveur, vraie base PostgreSQL ; seul le service IA est simulé, en HTTP. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT, properties = {
        "JWT_SECRET=" + ApiTest.JWT_SECRET, "STREAM_TICKET_SECRET=" + ApiTest.TICKET_SECRET,
        "INTERNAL_API_KEY=" + ApiTest.INTERNAL_KEY, "spring.test.metrics.export=true"})
abstract class ApiTest {
    static final String JWT_SECRET = "test-jwt-secret-0123456789-0123456789";
    static final String TICKET_SECRET = "test-ticket-secret-0123456789-0123456";
    static final String INTERNAL_KEY = "test-internal-key-0123456789-01234567";
    static final JsonMapper JSON = JsonMapper.builder().build();
    static final HttpClient HTTP = HttpClient.newHttpClient();
    static final byte[] JPEG = {(byte) 0xFF, (byte) 0xD8, (byte) 0xFF, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10};
    static final byte[] MP4 = "\0\0\0\u0018ftypmp42-contenu".getBytes(StandardCharsets.ISO_8859_1);

    record Response(int status, JsonNode json, HttpResponse<byte[]> raw) {
        String code() {
            return json.path("code").asString();
        }
    }

    record Account(String email, String token, String cookie) {
    }

    /** Service IA simulé : la réponse suivante est choisie par le test. */
    static final class FakeAi {
        static volatile int status;
        static volatile String body;
        static final List<String> requests = new CopyOnWriteArrayList<>();

        static void reply(int s, String b) {
            status = s;
            body = b;
        }

        static final HttpServer SERVER = start();

        private static HttpServer start() {
            try {
                var server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
                server.setExecutor(Executors.newCachedThreadPool());
                server.createContext("/", ex -> {
                    String received = new String(ex.getRequestBody().readAllBytes(), StandardCharsets.ISO_8859_1);
                    requests.add(ex.getRequestMethod() + " " + ex.getRequestURI() + "\n" + received);
                    byte[] out = body.getBytes(StandardCharsets.UTF_8);
                    ex.getResponseHeaders().add("Content-Type", "application/json");
                    ex.sendResponseHeaders(status, out.length);
                    ex.getResponseBody().write(out);
                    ex.close();
                });
                server.start();
                return server;
            } catch (IOException e) {
                throw new IllegalStateException(e);
            }
        }
    }

    static final Path MEDIA = tempDir();

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry r) {
        r.add("app.ai-service-url", () -> "http://127.0.0.1:" + FakeAi.SERVER.getAddress().getPort());
        r.add("app.media-dir", MEDIA::toString);
    }

    @Value("${local.server.port}")
    int port;
    @Autowired
    JdbcTemplate db;

    @BeforeEach
    void resetAi() {
        FakeAi.requests.clear();
        FakeAi.reply(500, "{}");
    }

    private static Path tempDir() {
        try {
            return Files.createTempDirectory("media");
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    static long storedFiles() throws IOException {
        try (var files = Files.list(MEDIA)) {
            return files.count();
        }
    }

    Response send(HttpRequest.Builder request) {
        try {
            var res = HTTP.send(request.build(), HttpResponse.BodyHandlers.ofByteArray());
            boolean json = res.headers().firstValue("Content-Type").orElse("").contains("json");
            return new Response(res.statusCode(),
                    json ? JSON.readTree(res.body()) : JSON.createObjectNode(), res);
        } catch (IOException | InterruptedException e) {
            throw new IllegalStateException(e);
        }
    }

    HttpRequest.Builder request(String method, String path, String token, String body) {
        var r = HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + path))
                .method(method, body == null ? BodyPublishers.noBody() : BodyPublishers.ofString(body));
        if (body != null) {
            r.header("Content-Type", "application/json");
        }
        return token == null ? r : r.header("Authorization", "Bearer " + token);
    }

    Response call(String method, String path, String token, String body) {
        return send(request(method, path, token, body));
    }

    Response get(String path, String token) {
        return call("GET", path, token, null);
    }

    Response cookieCall(String path, String cookie) {
        return send(request("POST", path, null, null).header("Cookie", "refresh_token=" + cookie));
    }

    Response login(String email, String password) {
        return call("POST", "/api/auth/login", null,
                "{\"email\":\"%s\",\"password\":\"%s\"}".formatted(email, password));
    }

    static String cookie(Response r) {
        return r.raw().headers().firstValue("Set-Cookie").orElseThrow().split(";")[0].split("=", 2)[1];
    }

    Account account() {
        String email = UUID.randomUUID() + "@example.com";
        var created = call("POST", "/api/auth/register", null,
                "{\"username\":\"Test\",\"email\":\"%s\",\"password\":\"motdepasse1\"}".formatted(email));
        if (created.status() != 201) {
            throw new IllegalStateException("inscription : " + created);
        }
        var tokens = login(email, "motdepasse1");
        return new Account(email, tokens.json().path("accessToken").asString(), cookie(tokens));
    }

    String session(Account a, String type) {
        return call("POST", "/api/sessions", a.token(), "{\"type\":\"" + type + "\"}")
                .json().path("session").path("id").asString();
    }

    Response upload(Account a, String sessionId, byte[] content) {
        return upload(a, sessionId, BodyPublishers.ofByteArray(content));
    }

    Response upload(Account a, String sessionId, HttpRequest.BodyPublisher content) {
        String head = "--limite\r\nContent-Disposition: form-data; name=\"file\"; filename=\"../../x.jpg\"\r\n"
                + "Content-Type: image/jpeg\r\n\r\n";
        return send(HttpRequest.newBuilder(
                        URI.create("http://127.0.0.1:" + port + "/api/sessions/" + sessionId + "/media"))
                .header("Authorization", "Bearer " + a.token())
                .header("Content-Type", "multipart/form-data; boundary=limite")
                .POST(BodyPublishers.concat(BodyPublishers.ofString(head), content,
                        BodyPublishers.ofString("\r\n--limite--\r\n"))));
    }

    Response push(String sessionId, String key, String body) {
        var r = request("POST", "/internal/sessions/" + sessionId + "/results", null, body);
        return send(key == null ? r : r.header("X-Internal-Key", key));
    }

    static String detection(Integer track, String cls, String level, double score) {
        return """
                {"trackId":%s,"frameNumber":3,"class":"%s","confidence":0.9,"bbox":[1.5,2,30,40],
                 "zone":"CENTRE","riskScore":%s,"riskLevel":"%s","timeMs":600,"firstSeenMs":0}"""
                .formatted(track, cls, score, level);
    }
}
