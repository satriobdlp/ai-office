FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TZ=Asia/Jakarta \
    DASHBOARD_HOST=0.0.0.0 \
    DASHBOARD_PORT=7860 \
    PORT=7860

# Hugging Face Spaces runs as user 1000
RUN useradd -m -u 1000 user

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Ensure data, vault, and Artifact directories exist and are writable by user 1000
RUN mkdir -p /app/data /app/backups /app/Artifact /app/vault && \
    chown -R user:user /app && \
    chmod -R 777 /app

USER user

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys,os;port=os.environ.get('PORT',7860);sys.exit(0 if urllib.request.urlopen(f'http://127.0.0.1:{port}/healthz',timeout=4).status==200 else 1)"

CMD ["python", "run.py", "serve"]
