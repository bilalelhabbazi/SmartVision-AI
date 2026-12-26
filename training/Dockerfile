# Préparation des données (léger), puis essai de l'entraînement sans GPU (étape « entrainement »).
# L'entraînement complet se fait sur Colab : colab_v2.ipynb.
FROM python:3.11-slim AS donnees
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN pip install --no-cache-dir numpy==2.4.6 pillow==13.0.0 pytest
WORKDIR /training
COPY . .
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

FROM python:3.11-slim AS entrainement
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu \
      torch==2.16.0 torchvision==0.29.2
WORKDIR /training
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
