FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# XGBoost's Linux wheel uses the GNU OpenMP runtime.
RUN apt-get update \
    && apt-get install --yes --no-install-recommends ca-certificates libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements-container.txt /tmp/stockwise-requirements/requirements-container.txt
RUN python -m pip install --upgrade pip \
    && python -m pip install --requirement /tmp/stockwise-requirements/requirements-container.txt

COPY backend/requirements.txt /tmp/stockwise-requirements/requirements.txt
RUN python -m pip install --requirement /tmp/stockwise-requirements/requirements.txt

RUN addgroup --system stockwise \
    && adduser --system --ingroup stockwise --home /app stockwise

COPY --chown=stockwise:stockwise backend /app/backend
COPY --chown=stockwise:stockwise ai /app/ai

USER stockwise
WORKDIR /app/backend

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"]

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
