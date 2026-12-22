from datetime import datetime, date
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from . import db, login_manager

CATEGORIES = ["Drinking", "Cooking", "Bathing/Showering", "Toilet Flushing", "Laundry",
              "Dishwashing", "Gardening", "Cleaning", "Other"]
ISSUES = ["Dirty water", "Low pressure", "Leakage", "Contamination", "Sanitation problem"]
STATUSES = ["Reported", "Verified", "Resolved"]


def _rel(cls):
    return db.relationship(cls, backref="user", cascade="all, delete-orphan")


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="user", nullable=False)
    household_size = db.Column(db.Integer, default=1, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    logs = _rel("WaterUsageLog")
    goals = _rel("ConservationGoal")
    alerts = _rel("Alert")
    challenges = _rel("UserChallenge")
    reports = _rel("WaterQualityReport")
    harvests = _rel("RainwaterHarvestLog")

    def set_password(self, pw):
        self.password_hash = generate_password_hash(pw)

    def check_password(self, pw):
        return check_password_hash(self.password_hash, pw)

    @property
    def is_admin(self):
        return self.role == "admin"


@login_manager.user_loader
def load_user(uid):
    return db.session.get(User, int(uid))


class WaterUsageLog(db.Model):
    __tablename__ = "water_usage_logs"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    category = db.Column(db.String(30), nullable=False)
    litres = db.Column(db.Float, nullable=False)
    logged_at = db.Column(db.DateTime, nullable=False, index=True)
    note = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class MeterReading(db.Model):
    __tablename__ = "meter_readings"
    id = db.Column(db.Integer, primary_key=True)
    meter_id = db.Column(db.String(50), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    previous_reading = db.Column(db.Float, nullable=False)
    current_reading = db.Column(db.Float, nullable=False)
    reading_date = db.Column(db.Date, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    owner = db.relationship("User")

    @property
    def consumption(self):
        return round(self.current_reading - self.previous_reading, 2)


class ConservationGoal(db.Model):
    __tablename__ = "conservation_goals"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    month = db.Column(db.String(7), nullable=False)  # YYYY-MM
    target_litres = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    __table_args__ = (db.UniqueConstraint("user_id", "month"),)


class Alert(db.Model):
    __tablename__ = "alerts"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    type = db.Column(db.String(30), nullable=False)
    severity = db.Column(db.String(10), default="warning")
    message = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Challenge(db.Model):
    __tablename__ = "challenges"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(255))
    target_litres = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class UserChallenge(db.Model):
    __tablename__ = "user_challenges"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    challenge_id = db.Column(db.Integer, db.ForeignKey("challenges.id"), nullable=False)
    baseline_daily = db.Column(db.Float, default=0)
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)
    challenge = db.relationship("Challenge")
    __table_args__ = (db.UniqueConstraint("user_id", "challenge_id"),)


class WaterQualityReport(db.Model):
    __tablename__ = "water_quality_reports"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    issue_type = db.Column(db.String(40), nullable=False)
    location = db.Column(db.String(150))
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default="Reported")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ReportExtra(db.Model):
    """Photo and location for a report (separate table, so no migration is needed)."""
    __tablename__ = "report_extras"
    report_id = db.Column(db.Integer, db.ForeignKey("water_quality_reports.id"), primary_key=True)
    lat = db.Column(db.Float)
    lng = db.Column(db.Float)
    ward = db.Column(db.String(80))
    photo = db.Column(db.Text(2**24 - 1))
    report = db.relationship(WaterQualityReport, backref=db.backref("extra", uselist=False, cascade="all, delete-orphan"))


class Tariff(db.Model):
    __tablename__ = "tariffs"
    id = db.Column(db.Integer, primary_key=True)
    rate_per_1000_litres = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(5), default="INR")
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class RainwaterHarvestLog(db.Model):
    __tablename__ = "rainwater_harvest_logs"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    source = db.Column(db.String(20), default="Rainwater")  # Rainwater / Greywater
    litres = db.Column(db.Float, nullable=False)
    logged_on = db.Column(db.Date, default=date.today)
    note = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
