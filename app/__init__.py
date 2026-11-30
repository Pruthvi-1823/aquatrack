import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = "main.login"


def create_app(test_config=None):
    app = Flask(__name__)
    uri = os.getenv("DATABASE_URL") or "mysql+pymysql://{u}:{p}@{h}:{port}/{n}".format(
        u=os.getenv("DB_USER", "aquatrack"), p=os.getenv("DB_PASSWORD", "aquatrack_pw"),
        h=os.getenv("DB_HOST", "localhost"), port=os.getenv("DB_PORT", "3306"),
        n=os.getenv("DB_NAME", "aquatrack"))
    app.config.update(SECRET_KEY=os.getenv("SECRET_KEY", "dev-secret-change-me"),
                      SQLALCHEMY_DATABASE_URI=uri, SQLALCHEMY_TRACK_MODIFICATIONS=False)
    if test_config:
        app.config.update(test_config)
    db.init_app(app)
    login_manager.init_app(app)
    from .routes import bp
    app.register_blueprint(bp)
    with app.app_context():
        from . import models  # noqa
        db.create_all()
    return app
