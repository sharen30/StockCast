FROM node:24-bookworm-slim AS dashboard
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=2 STOCKCAST_HOST=0.0.0.0 STOCKCAST_DB=/app/data/stockcast.db
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 stockcast && mkdir /app/data && chown stockcast:stockcast /app/data
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY stockcast/ ./stockcast/
COPY scripts/ ./scripts/
COPY --from=dashboard /web/dist ./frontend/dist
USER stockcast
EXPOSE 8000
HEALTHCHECK --interval=20s --timeout=5s --start-period=60s --retries=3 CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/api/health', timeout=3).read()"]
CMD ["python","-m","stockcast","--demo"]
