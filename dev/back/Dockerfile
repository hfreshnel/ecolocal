# Mirror of the official image: Docker Hub pulls stall on the server.
FROM public.ecr.aws/docker/library/python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

# wget: Coolify checks the container health from inside it.
RUN apt-get update && apt-get install -y --no-install-recommends wget && rm -rf /var/lib/apt/lists/*

WORKDIR /srv
COPY requirements.txt .
# The server network drops connections to PyPI: wait longer and retry.
RUN pip install --timeout 120 --retries 10 -r requirements.txt

COPY app ./app
COPY migrations ./migrations

RUN useradd --create-home --uid 10001 riveo
USER riveo

EXPOSE 8000
# /health never touches the database, so the health check does not keep Neon awake.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
