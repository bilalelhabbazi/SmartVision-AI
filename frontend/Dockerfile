# --- Dépendances ---
FROM node:24-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

# --- Développement : le code source est monté par Docker Compose (profil dev) ---
FROM deps AS dev
COPY . .
CMD ["npm", "run", "dev"]

# --- Tests ---
FROM deps AS test
COPY . .
CMD ["npm", "test"]

# --- Compilation : la vérification des types bloque en cas d'erreur ---
FROM deps AS build
COPY . .
RUN npm run build

# --- Exécution ---
FROM nginxinc/nginx-unprivileged:stable-alpine AS runtime
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --retries=6 \
  CMD wget -qO- http://127.0.0.1:8080/healthz >/dev/null || exit 1
