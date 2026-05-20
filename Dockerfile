FROM python:3.11-slim

# ArenaGo / hackathon defaults (entrypoint also passes --mode sandbox).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ALPHAFORGE_DATA_DIR=/data \
    ALPHAFORGE_CONFIG_DIR=/app/configs \
    ALPHAFORGE_MODE=sandbox

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN chmod +x /app/entrypoint.sh

VOLUME ["/data"]

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["agent"]
