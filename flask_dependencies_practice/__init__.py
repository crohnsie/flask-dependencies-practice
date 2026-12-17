import os

from flask import Flask, jsonify

from .config import config_by_name


def create_app(config_name=None):
    if config_name is None:
        config_name = os.getenv("APP_CONFIG", "development")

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

    @app.errorhandler(400)
    def handle_bad_request(error):
        return jsonify(
            code="bad_request",
            message=error.description,
        ), 400

    @app.errorhandler(401)
    def handle_unauthorized(error):
        return jsonify(
            code="unauthorized",
            message="Invalid credentials",
        ), 401

    @app.errorhandler(403)
    def handle_forbidden(error):
        return jsonify(
            code="forbidden",
            message="Access denied",
        ), 403

    @app.errorhandler(404)
    def handle_not_found(error):
        return jsonify(
            code="not_found",
            message="Not found",
        ), 404

    @app.errorhandler(500)
    def handle_internal_server_error(error):
        return jsonify(
            code="internal_server_error",
            message="An unexpected error occurred",
        ), 500

    return app