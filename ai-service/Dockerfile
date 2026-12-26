# --- Étape 1 : photo de test fournie avec Ultralytics (bibliothèque non installée) ---
FROM python:3.11-slim AS photo
RUN pip download --no-cache-dir --no-deps -d /tmp ultralytics==8.4.250 \
 && python -c "import glob, zipfile; open('/bus.jpg', 'wb').write(zipfile.ZipFile(glob.glob('/tmp/*.whl')[0]).read('ultralytics/assets/bus.jpg'))"

# --- Étape 2 : service d'inférence ------------------------------------------
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MODEL_PATH=/models/smartvision-v2-s.onnx \
    MODEL_VERSION=smartvision-v2-s

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
 && useradd --create-home app

COPY models/smartvision-v2-s.onnx /models/smartvision-v2-s.onnx
COPY app ./app

USER app
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=6 \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health', timeout=2)"
# --ws-max-size : au-delà, la connexion est coupée avant même que le service lise le message
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--ws-max-size", "2097152"]

# --- Étape 3 : tests (docker build --target test) ---------------------------
FROM runtime AS test
USER root
COPY requirements-test.txt .
RUN pip install --no-cache-dir -r requirements-test.txt
COPY --from=photo /bus.jpg tests/assets/bus.jpg
COPY pytest.ini .
COPY tests ./tests
USER app
CMD ["python", "-m", "pytest", "-q"]
