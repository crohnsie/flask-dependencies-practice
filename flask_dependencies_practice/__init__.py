from flask import Flask

from .config import config_by_name


def create_app(config_name):
    if config_name not in config_by_name:
        raise ValueError(f"Unknown configuration: {config_name!r}")

    app = Flask(__name__)

    config_class = config_by_name[config_name]
    app.config.from_object(config_class)

    from .extensions import db, migrate

    db.init_app(app)
    migrate.init_app(app, db)

    from . import models

    from .auth import auth_bp
    from .goals import goals_bp
    from .main import main_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(goals_bp)

    return app