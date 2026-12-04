FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    GOLDEN_SET_PATH=/srv/proofdesk/evals/golden-set.json

WORKDIR /srv/proofdesk/backend

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY evals /srv/proofdesk/evals
COPY backend /srv/proofdesk/backend
RUN chmod +x /srv/proofdesk/backend/docker-entrypoint.sh && \
    useradd --create-home --shell /bin/bash appuser && \
    chown -R appuser:appuser /srv/proofdesk

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)" || exit 1

ENTRYPOINT ["/srv/proofdesk/backend/docker-entrypoint.sh"]
