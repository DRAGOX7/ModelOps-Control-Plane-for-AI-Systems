FROM python:3.11-slim@sha256:00af38ae2ed311628970782e8a2d7f014d8909dbc63cb97bc0a158187f4db045

WORKDIR /app

RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir \
        "mlflow==3.15.1" \
        "cryptography==49.0.0" \
        boto3 \
        psycopg2-binary \
    && python -m pip install --no-cache-dir --upgrade --force-reinstall \
        "setuptools==83.0.0" \
        "wheel>=0.46.2" \
        "jaraco.context>=6.1.0" \
    && python -m pip uninstall -y pip \
    && python -c "import importlib.util, importlib.metadata; assert importlib.util.find_spec('pip') is None; assert importlib.metadata.version('setuptools') == '83.0.0'"

EXPOSE 5000
