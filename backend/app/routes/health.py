"""
Health check endpoint — used by UptimeRobot and CI/CD smoke tests.
GET /api/v1/health → 200 OK
"""
from flask import Blueprint
from datetime import datetime, timezone
from app.database import get_db

health_bp = Blueprint("health", __name__)


@health_bp.route("/health", methods=["GET"])
def health_check():
    """Simple health check. Also pings MongoDB."""
    db_status = "ok"
    try:
        get_db().command("ping")
    except Exception:
        db_status = "unreachable"

    return {
        "success": True,
        "status": "ok",
        "database": db_status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "1.0.0",
    }, 200
