"""
Response helpers — ensures every API response follows the same shape:
{ success: bool, data: {}, error: str|null, timestamp: ISO8601 }
"""
from datetime import datetime, timezone
from flask import jsonify


def success_response(data, status_code=200, message=None):
    """Return a successful JSON response."""
    response = {
        "success": True,
        "data": data,
        "error": None,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    if message:
        response["message"] = message
    return jsonify(response), status_code


def error_response(message, status_code=400, details=None):
    """Return an error JSON response."""
    response = {
        "success": False,
        "data": None,
        "error": message,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    if details:
        response["details"] = details
    return jsonify(response), status_code
