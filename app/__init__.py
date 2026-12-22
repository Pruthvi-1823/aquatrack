import os
import ssl
from flask import Flask
from sqlalchemy.engine import URL
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = "main.login"


def build_db_uri():
    """DATABASE_URL wins; otherwise build a MySQL URL from DB_* vars (password is URL-escaped safely)."""
    if os.getenv("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    return URL.create(
        "mysql+pymysql", username=os.getenv("DB_USER", "aquatrack"), password=os.getenv("DB_PASSWORD", "aquatrack_pw"),
        host=os.getenv("DB_HOST", "localhost"), port=int(os.getenv("DB_PORT", "3306")),
        database=os.getenv("DB_NAME", "aquatrack")).render_as_string(hide_password=False)


def engine_options():
    """Reconnect-safe pool; DB_SSL=true enables TLS (needed by cloud MySQL such as TiDB Cloud)."""
    opts = {"pool_pre_ping": True, "pool_recycle": 280}
    if os.getenv("DB_SSL", "").lower() in ("1", "true", "yes"):
        opts["connect_args"] = {"ssl": ssl.create_default_context()}
    return opts


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=os.getenv("SECRET_KEY", "dev-secret-change-me"),
                      SQLALCHEMY_DATABASE_URI=build_db_uri(), SQLALCHEMY_TRACK_MODIFICATIONS=False,
                      SQLALCHEMY_ENGINE_OPTIONS=engine_options())
    if test_config:
        app.config.update(test_config)
    db.init_app(app)
    login_manager.init_app(app)
    from .routes import bp
    from .smart import bp as smart_bp
    from .observability import init_observability
    app.register_blueprint(bp)
    app.register_blueprint(smart_bp)
    init_observability(app)
    with app.app_context():
        from . import models
        db.create_all()
        for old, new in (("Pending", "Reported"), ("In Progress", "Verified")):
            models.WaterQualityReport.query.filter_by(status=old).update({"status": new})
        db.session.commit()
    return app
