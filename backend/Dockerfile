# The server, ready to run on any host that runs containers (Render, Fly.io,
# Google Cloud Run, Railway...). Build from backend/:
#   docker build -t win-win-server .
# Settings come from environment variables; see docs/DEPLOY.md.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Run as an ordinary user, not root.
RUN useradd --create-home --uid 10001 app
USER app

EXPOSE 8000
CMD ["gunicorn", "-c", "gunicorn.conf.py", "init:app"]
