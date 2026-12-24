# --- Étape 1 : télécharger YOLO11n et l'exporter en ONNX -------------------
# PyTorch n'est utilisé qu'ici : l'image finale reste légère.
FROM python:3.11-slim AS export

RUN apt-get update \
 && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu \
      torch==2.16.0 torchvision==0.29.2 \
 && pip install --no-cache-dir ultralytics==8.4.250 onnx==1.24.0 onnxslim==0.1.101

WORKDIR /export
ARG IMGSZ=640
RUN yolo export model=yolo11n.pt format=onnx imgsz=${IMGSZ} opset=17 simplify=True \
 && mkdir -p /out \
 && mv yolo11n.onnx /out/model.onnx
# Photo de test fournie avec Ultralytics (aucun téléchargement)
RUN cp "$(python -c 'import ultralytics, pathlib; print(pathlib.Path(ultralytics.__file__).parent / "assets" / "bus.jpg")')" /out/bus.jpg

# --- Étape 2 : service d'inférence ------------------------------------------
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MODEL_PATH=/models/model.onnx \
    EXTRA_MODEL_PATH=/models/smartvision-v1.onnx \
    MODEL_VERSION=yolo11n-coco+smartvision-v1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
 && useradd --create-home app

COPY --from=export /out/model.onnx /models/model.onnx
COPY models/smartvision-v1.onnx /models/smartvision-v1.onnx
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
COPY --from=export /out/bus.jpg tests/assets/bus.jpg
COPY pytest.ini .
COPY tests ./tests
USER app
CMD ["python", "-m", "pytest", "-q"]
