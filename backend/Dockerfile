# --- Dépendances Maven (en cache tant que pom.xml ne change pas) ---
FROM maven:3.9-eclipse-temurin-21 AS deps
WORKDIR /build
COPY pom.xml .
RUN mvn -B -q dependency:go-offline

# --- Compilation ---
FROM deps AS build
COPY src/main src/main
RUN mvn -B -q package -DskipTests -Djacoco.skip=true

# --- Tests : lancés avec compose.test.yml, qui fournit PostgreSQL ---
FROM build AS test
COPY src/test src/test
# Un test sans base : compile et télécharge le moteur JUnit, que Maven ne charge sinon qu'au lancement
RUN mvn -B -q test -Dtest=LoginLimiterTest -Djacoco.skip=true
CMD ["mvn", "-B", "-o", "test"]

# --- Exécution ---
FROM eclipse-temurin:21-jre-alpine AS runtime
RUN adduser -D -H app && mkdir /media-data && chown app /media-data
COPY --from=build /build/target/backend.jar /app/backend.jar
USER app
ENV MEDIA_DIR=/media-data JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=60"
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=5s --start-period=60s --retries=6 \
  CMD wget -qO- http://127.0.0.1:8080/actuator/health >/dev/null || exit 1
CMD ["java", "-jar", "/app/backend.jar"]
