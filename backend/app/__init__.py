"""
SME Intelligence Platform — Flask Application Factory
"""
from flask import Flask
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from app.config import Config
from app.database import init_db

# Extensions (initialized here, attached in create_app)
jwt = JWTManager()
limiter = Limiter(key_func=get_remote_address)


def create_app(config=None):
    """Application factory — creates and configures the Flask app."""
    app = Flask(__name__)

    # Load config
    app.config.from_object(Config)
    if config:
        app.config.update(config)

    # Initialize extensions
    CORS(app, origins=[app.config.get("FRONTEND_URL", "http://localhost:5173")])
    jwt.init_app(app)
    limiter.init_app(app)

    # Initialize database
    init_db(app)

    # Register blueprints (routes)
    from app.routes.auth import auth_bp
    from app.routes.invoice import invoice_bp
    from app.routes.supplier import supplier_bp
    from app.routes.milestone import milestone_bp
    from app.routes.health import health_bp

    app.register_blueprint(health_bp, url_prefix="/api/v1")
    app.register_blueprint(auth_bp, url_prefix="/api/v1/auth")
    app.register_blueprint(invoice_bp, url_prefix="/api/v1/invoice")
    app.register_blueprint(supplier_bp, url_prefix="/api/v1/supplier")
    app.register_blueprint(milestone_bp, url_prefix="/api/v1/milestone")

    # Global error handlers
    @app.errorhandler(404)
    def not_found(e):
        return {"success": False, "error": "Resource not found", "data": None}, 404

    @app.errorhandler(429)
    def rate_limited(e):
        return {"success": False, "error": "Rate limit exceeded. Please slow down.", "data": None}, 429

    @app.errorhandler(500)
    def server_error(e):
        return {"success": False, "error": "Internal server error", "data": None}, 500

    return app
