FROM python:3.11-slim

RUN pip install --no-cache-dir mlflow==3.18.2 psycopg2-binary==2.9.13 \
 && useradd --create-home mlflow \
 && mkdir /mlartifacts \
 && chown mlflow /mlartifacts

USER mlflow
WORKDIR /home/mlflow
EXPOSE 5000

# L'adresse de la base est lue dans MLFLOW_BACKEND_STORE_URI.
CMD ["mlflow", "server", \
     "--host", "0.0.0.0", "--port", "5000", "--workers", "1", \
     "--artifacts-destination", "/mlartifacts", \
     "--allowed-hosts", "localhost:*,127.0.0.1:*,mlflow:*"]
