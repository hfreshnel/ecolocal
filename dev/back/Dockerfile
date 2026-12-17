# Mirror of the official image: Docker Hub pulls stall on the server.
FROM public.ecr.aws/docker/library/python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /srv
COPY requirements.lock .
# The server network to PyPI is slow and drops: every version is pinned, no resolution, wheels only.
RUN pip install --timeout 120 --retries 10 --no-deps --only-binary :all: -r requirements.lock

COPY app ./app
COPY migrations ./migrations
COPY console ./console
COPY pipelines ./pipelines

# The database address saved from /setup/ lives on a persistent volume mounted at /data (D32).
ENV RIVEO_STATE_DIR=/data
RUN useradd --create-home --uid 10001 riveo && mkdir -p /data && chown riveo:riveo /data
VOLUME /data
USER riveo

EXPOSE 8000
# /health never touches the database, so the health check does not keep Neon awake.
# Python does the check: no apt package needed (the server reaches Debian mirrors badly).
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"]

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
