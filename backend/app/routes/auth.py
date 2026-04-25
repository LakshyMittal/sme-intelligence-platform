"""
Auth Routes — Register, Login, Refresh Token
POST /api/v1/auth/register
POST /api/v1/auth/login
POST /api/v1/auth/refresh
GET  /api/v1/auth/me
"""
from flask import Blueprint, request
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    get_jwt_identity,
    jwt_required,
)
import bcrypt
from datetime import datetime, timezone

from app.database import get_db
from app.utils.response import success_response, error_response
from app.utils.validators import validate_email

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["POST"])
def register():
    """Create a new user account."""
    data = request.get_json()
    if not data:
        return error_response("Request body is required")

    # Validate required fields
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    name = data.get("name", "").strip()

    if not email or not password or not name:
        return error_response("email, password, and name are required")

    if not validate_email(email):
        return error_response("Invalid email format")

    if len(password) < 8:
        return error_response("Password must be at least 8 characters")

    db = get_db()

    # Check if email already exists
    if db.users.find_one({"email": email}):
        return error_response("An account with this email already exists", 409)

    # Hash password
    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12))

    # Create user document
    user = {
        "email": email,
        "password_hash": password_hash,
        "name": name,
        "gstin": data.get("gstin"),
        "plan": "free",
        "created_at": datetime.now(timezone.utc),
        "last_login": None,
    }

    result = db.users.insert_one(user)
    user_id = str(result.inserted_id)

    # Generate tokens
    access_token = create_access_token(identity=user_id)
    refresh_token = create_refresh_token(identity=user_id)

    return success_response(
        {
            "user_id": user_id,
            "name": name,
            "email": email,
            "plan": "free",
            "access_token": access_token,
            "refresh_token": refresh_token,
        },
        201,
        "Account created successfully",
    )


@auth_bp.route("/login", methods=["POST"])
def login():
    """Authenticate user and return JWT tokens."""
    data = request.get_json()
    if not data:
        return error_response("Request body is required")

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not email or not password:
        return error_response("email and password are required")

    db = get_db()
    user = db.users.find_one({"email": email})

    if not user:
        return error_response("Invalid email or password", 401)

    # Verify password
    if not bcrypt.checkpw(password.encode("utf-8"), user["password_hash"]):
        return error_response("Invalid email or password", 401)

    user_id = str(user["_id"])

    # Update last login
    db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {"last_login": datetime.now(timezone.utc)}},
    )

    # Generate tokens
    access_token = create_access_token(identity=user_id)
    refresh_token = create_refresh_token(identity=user_id)

    return success_response(
        {
            "user_id": user_id,
            "name": user["name"],
            "email": user["email"],
            "plan": user.get("plan", "free"),
            "access_token": access_token,
            "refresh_token": refresh_token,
        },
        200,
        "Login successful",
    )


@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    """Use refresh token to get a new access token."""
    user_id = get_jwt_identity()
    new_access_token = create_access_token(identity=user_id)
    return success_response({"access_token": new_access_token})


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def get_current_user():
    """Get the currently authenticated user's profile."""
    from bson import ObjectId

    user_id = get_jwt_identity()
    db = get_db()

    user = db.users.find_one({"_id": ObjectId(user_id)})
    if not user:
        return error_response("User not found", 404)

    return success_response(
        {
            "user_id": str(user["_id"]),
            "name": user["name"],
            "email": user["email"],
            "gstin": user.get("gstin"),
            "plan": user.get("plan", "free"),
            "created_at": user["created_at"].isoformat(),
        }
    )
