# ---------- Stage 1: build wheels ----------
FROM python:3.12-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.txt

# ---------- Stage 2: small, non-root runtime image ----------
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /code
COPY --from=builder /wheels /wheels
COPY requirements.txt .
RUN pip install --no-cache-dir --no-index --find-links=/wheels -r requirements.txt && rm -rf /wheels
COPY . .
RUN sed -i 's/\r$//' docker-entrypoint.sh && chmod +x docker-entrypoint.sh && useradd --create-home --uid 10001 appuser && chown -R appuser /code
USER 10001
EXPOSE 5000
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=3 \
  CMD python -c "import os,urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT','5000'), timeout=2).status==200 else 1)"
ENTRYPOINT ["./docker-entrypoint.sh"]
# 1 worker + threads keeps Prometheus metrics accurate (single process registry)
# Binds to $PORT (Render sets it); falls back to 5000 locally / in Compose
CMD ["sh", "-c", "exec gunicorn -b 0.0.0.0:${PORT:-5000} --workers 1 --threads 8 --access-logfile - wsgi:app"]
