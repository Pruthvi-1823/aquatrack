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
