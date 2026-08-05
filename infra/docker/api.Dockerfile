FROM python:3.11-slim@sha256:00af38ae2ed311628970782e8a2d7f014d8909dbc63cb97bc0a158187f4db045

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONPATH=/app/src

COPY requirements-api.txt pyproject.toml README.md ./
COPY src ./src

RUN python -m pip install --upgrade pip \
    && pip install --no-cache-dir -r requirements-api.txt \
    && pip install --no-cache-dir -e . \
    && python -m pip install --no-cache-dir --upgrade "wheel>=0.46.2" "jaraco.context>=6.1.0" \
    && python -m pip install --no-cache-dir --upgrade --force-reinstall "setuptools==83.0.0" \
    && python -m pip uninstall -y pip \
    && python -c "import importlib.util, importlib.metadata; assert importlib.util.find_spec('pip') is None; assert importlib.metadata.version('setuptools') == '83.0.0'"

EXPOSE 8000

CMD ["uvicorn", "modelops.serving.app:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "30"]
