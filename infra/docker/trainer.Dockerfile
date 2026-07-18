FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONPATH=/app/src

COPY requirements-api.txt pyproject.toml README.md ./
COPY src ./src

RUN python -m pip install --upgrade "pip" "setuptools==83.0.0" "wheel>=0.46.2" \
    && pip install --no-cache-dir -r requirements-api.txt \
    && pip install --no-cache-dir -e .

CMD ["python", "-m", "modelops.training.train"]
