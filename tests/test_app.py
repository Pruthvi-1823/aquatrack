from datetime import datetime
import pytest
from app import create_app, db
from app.models import User, WaterUsageLog, Alert
from app import utils as U


@pytest.fixture
def client():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with app.app_context():
        yield app.test_client()
        db.session.remove()
        db.drop_all()


def register_login(c, email="a@b.com"):
    c.post("/register", data={"name": "A", "email": email, "password": "secret1", "household_size": 2})
    return c.post("/login", data={"email": email, "password": "secret1"}, follow_redirects=True)


def test_landing(client):
    assert b"AquaTrack" in client.get("/").data


def test_register_login_dashboard(client):
    assert b"Today" in register_login(client).data


def test_password_hashed(client):
    register_login(client)
    assert User.query.first().password_hash != "secret1"


def test_log_usage_and_stats(client):
    register_login(client)
    now = datetime.now()
    client.post("/usage", data={"category": "Laundry", "litres": "120", "date": now.strftime("%Y-%m-%d"), "time": "10:00"})
    u = User.query.first()
    assert U.stats(u)["today"] == 120


def test_overnight_alert_and_score(client):
    register_login(client)
    u = User.query.first()
    now = datetime.now().replace(hour=2, minute=0)
    db.session.add(WaterUsageLog(user_id=u.id, category="Other", litres=30, logged_at=now))
    db.session.commit()
    U.check_alerts(u); db.session.commit()
    assert Alert.query.filter_by(type="overnight").count() == 1
    assert 0 <= U.footprint_score(u) <= 100


def test_admin_forbidden_for_user(client):
    register_login(client)
    assert client.get("/admin").status_code == 403


def test_health_endpoint(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.get_json()["status"] == "ok"


def test_ready_checks_database(client):
    r = client.get("/ready")
    assert r.status_code == 200 and r.get_json()["database"] == "up"


def test_metrics_exposed(client):
    client.get("/")
    body = client.get("/metrics").data.decode()
    assert "aquatrack_http_requests_total" in body
    assert "aquatrack_users_total" in body


def test_request_id_header(client):
    assert client.get("/", headers={"X-Request-ID": "abc123"}).headers["X-Request-ID"] == "abc123"


def test_usage_validation_rejects_bad_input(client):
    register_login(client)
    client.post("/usage", data={"category": "Laundry", "litres": "-5", "date": "2026-01-01", "time": "10:00"})
    assert WaterUsageLog.query.count() == 0


def test_meter_consumption_and_bill():
    from app.models import MeterReading
    assert MeterReading(previous_reading=100, current_reading=250.5).consumption == 150.5


def test_user_pages_load(client):
    register_login(client)
    for path in ["/dashboard", "/usage", "/challenges", "/harvest", "/quality", "/leaderboard", "/report", "/profile", "/api/dashboard"]:
        assert client.get(path).status_code == 200, path


def test_csv_export(client):
    register_login(client)
    client.post("/usage", data={"category": "Cooking", "litres": "15", "date": datetime.now().strftime("%Y-%m-%d"), "time": "09:00"})
    r = client.get("/export.csv")
    assert r.mimetype == "text/csv" and b"Cooking" in r.data


def test_goal_and_alert_threshold(client):
    register_login(client)
    client.post("/goal", data={"target": "100"})
    client.post("/usage", data={"category": "Laundry", "litres": "95", "date": datetime.now().strftime("%Y-%m-%d"), "time": "10:00"})
    client.get("/dashboard")
    assert Alert.query.filter_by(type="goal_80").count() == 1


def test_water_quality_report_and_harvest(client):
    from app.models import WaterQualityReport, RainwaterHarvestLog
    register_login(client)
    client.post("/quality", data={"issue_type": "Leakage", "location": "Block A", "description": "pipe"})
    client.post("/harvest", data={"litres": "200", "source": "Rainwater"})
    assert WaterQualityReport.query.count() == 1 and RainwaterHarvestLog.query.count() == 1


def test_admin_can_open_dashboard_and_add_meter(client):
    from app.models import MeterReading
    a = User(name="Admin", email="admin@x.com", role="admin"); a.set_password("secret1")
    db.session.add(a); db.session.commit()
    client.post("/login", data={"email": "admin@x.com", "password": "secret1"})
    assert client.get("/admin").status_code == 200
    client.post("/admin/meter", data={"meter_id": "M1", "previous": "10", "current": "60", "date": "2026-01-01"})
    assert MeterReading.query.first().consumption == 50


def test_db_uri_escapes_special_characters(monkeypatch):
    from app import build_db_uri
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("DB_PASSWORD", "p@ss/w:rd")
    uri = build_db_uri()
    assert "p%40ss%2Fw%3Ard" in uri and uri.startswith("mysql+pymysql://")


def test_tls_option_for_cloud_mysql(monkeypatch):
    import ssl
    from app import engine_options
    monkeypatch.setenv("DB_SSL", "true")
    assert isinstance(engine_options()["connect_args"]["ssl"], ssl.SSLContext)
    monkeypatch.setenv("DB_SSL", "false")
    assert "connect_args" not in engine_options()


def test_smart_sync_is_idempotent_and_exports(client):
    register_login(client)
    client.post("/meter/sync")
    n = WaterUsageLog.query.count()
    client.post("/meter/sync")
    assert n > 0 and WaterUsageLog.query.count() - n <= 1
    assert client.get("/certificate.pdf").data.startswith(b"%PDF")
    assert b"harvested" in client.get("/impact.csv").data


def test_slab_tariff():
    assert U.estimate_bill(10000)[0] == round(8 * 8.76 + 2 * 14.42, 2)


def test_reset_needs_confirmation(client):
    register_login(client)
    client.post("/meter/sync")
    client.post("/reset-data")
    assert WaterUsageLog.query.count() > 0
    client.post("/reset-data", data={"confirm": "RESET"})
    assert WaterUsageLog.query.count() == 0
