"""Observability: health probes, Prometheus metrics and structured JSON logs."""
import json
import logging
import time
import uuid
from flask import Blueprint, Response, g, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from sqlalchemy import text

from . import db

obs = Blueprint("obs", __name__)

REQUESTS = Counter("aquatrack_http_requests_total", "HTTP requests", ["method", "endpoint", "status"])
LATENCY = Histogram("aquatrack_http_request_duration_seconds", "Request latency", ["endpoint"],
                    buckets=(.01, .025, .05, .1, .25, .5, 1, 2.5, 5))
USERS = Gauge("aquatrack_users_total", "Registered users")
LITRES = Gauge("aquatrack_litres_logged_total", "Total litres logged by all users")
ALERTS = Gauge("aquatrack_active_alerts", "Active (undismissed) leak / usage alerts")
REPORTS = Gauge("aquatrack_pending_quality_reports", "Water-quality reports not yet resolved")


class JsonFormatter(logging.Formatter):
    def format(self, record):
        data = {"ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"), "level": record.levelname,
                "logger": record.name, "msg": record.getMessage()}
        data.update(getattr(record, "extra_fields", {}))
        return json.dumps(data)


def setup_logging(app):
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    app.logger.handlers = [handler]
    app.logger.setLevel(logging.INFO)
    app.logger.propagate = False


def init_observability(app):
    setup_logging(app)
    app.register_blueprint(obs)

    @app.before_request
    def _start():
        g._t0 = time.perf_counter()
        g.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]

    @app.after_request
    def _record(resp):
        endpoint = request.url_rule.rule if request.url_rule else "unmatched"
        elapsed = time.perf_counter() - getattr(g, "_t0", time.perf_counter())
        if endpoint != "/metrics":
            REQUESTS.labels(request.method, endpoint, resp.status_code).inc()
            LATENCY.labels(endpoint).observe(elapsed)
            if endpoint not in ("/health", "/static/<path:filename>"):
                app.logger.info("request", extra={"extra_fields": {
                    "request_id": g.request_id, "method": request.method, "path": request.path,
                    "status": resp.status_code, "ms": round(elapsed * 1000, 1)}})
        resp.headers["X-Request-ID"] = g.request_id
        return resp


@obs.route("/health")
def health():
    """Liveness probe: process is up (no DB call)."""
    return jsonify(status="ok")


@obs.route("/ready")
def ready():
    """Readiness probe: app can reach the database."""
    try:
        db.session.execute(text("SELECT 1"))
        return jsonify(status="ready", database="up")
    except Exception as exc:  # noqa: BLE001
        return jsonify(status="not-ready", database="down", error=str(exc)[:120]), 503


@obs.route("/metrics")
def metrics():
    from .models import Alert, User, WaterQualityReport, WaterUsageLog
    try:
        USERS.set(User.query.count())
        LITRES.set(float(db.session.query(db.func.coalesce(db.func.sum(WaterUsageLog.litres), 0)).scalar()))
        ALERTS.set(Alert.query.filter_by(is_active=True).count())
        REPORTS.set(WaterQualityReport.query.filter(WaterQualityReport.status != "Resolved").count())
    except Exception:  # noqa: BLE001 - metrics must never crash the scrape
        db.session.rollback()
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)
