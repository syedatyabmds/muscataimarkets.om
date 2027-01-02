FROM python:3.13-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
RUN useradd --system --no-create-home forms
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app

FROM base AS test
COPY requirements-test.txt .
RUN pip install --no-cache-dir -r requirements-test.txt
COPY tests tests
USER forms
CMD ["python", "-m", "pytest", "-p", "no:cacheprovider", "-q", "tests"]

FROM base AS api
USER forms
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --start-interval=3s \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"]
# One process, because the rate limit is kept in memory. Only Caddy can reach the
# app, so its X-Forwarded-For header is trusted. uvicorn's own access log is off
# because it records visitors' addresses.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips", "*", "--no-access-log", "--no-server-header", \
     "--limit-concurrency", "50"]
