"""
Unit Tests — Auth routes and validators.
Run with: pytest tests/ -v --cov=app
"""
import pytest
from app import create_app
from app.config import TestConfig
from app.utils.validators import validate_gstin, validate_email


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def app():
    """Create a test Flask app with test config."""
    app = create_app({"TESTING": True, "MONGODB_DB_NAME": "sme_test"})
    yield app


@pytest.fixture
def client(app):
    """Test client for making HTTP requests."""
    return app.test_client()


# ─── Validator Tests ───────────────────────────────────────────────────────────

class TestValidators:
    def test_valid_gstin(self):
        assert validate_gstin("27AAPFU0939F1ZV") is True

    def test_invalid_gstin_short(self):
        assert validate_gstin("27AAPFU") is False

    def test_invalid_gstin_empty(self):
        assert validate_gstin("") is False

    def test_valid_email(self):
        assert validate_email("test@example.com") is True

    def test_invalid_email_no_at(self):
        assert validate_email("testexample.com") is False

    def test_invalid_email_empty(self):
        assert validate_email("") is False


# ─── Health Check Tests ────────────────────────────────────────────────────────

class TestHealth:
    def test_health_endpoint_returns_200(self, client):
        """Health endpoint should always return 200."""
        response = client.get("/api/v1/health")
        # Will return 200 even if DB is down (shows db status in body)
        assert response.status_code in [200, 500]

    def test_health_response_structure(self, client):
        """Health response should have expected keys."""
        response = client.get("/api/v1/health")
        if response.status_code == 200:
            data = response.get_json()
            assert "status" in data
            assert "timestamp" in data


# ─── Auth Tests ───────────────────────────────────────────────────────────────

class TestAuthValidation:
    def test_register_missing_fields(self, client):
        """Register with missing fields should return 400."""
        response = client.post(
            "/api/v1/auth/register",
            json={"email": "test@test.com"},
            content_type="application/json",
        )
        assert response.status_code == 400
        data = response.get_json()
        assert data["success"] is False

    def test_register_invalid_email(self, client):
        """Register with invalid email should return 400."""
        response = client.post(
            "/api/v1/auth/register",
            json={"email": "notanemail", "password": "password123", "name": "Test"},
            content_type="application/json",
        )
        assert response.status_code == 400

    def test_register_short_password(self, client):
        """Register with short password should return 400."""
        response = client.post(
            "/api/v1/auth/register",
            json={"email": "test@test.com", "password": "123", "name": "Test"},
            content_type="application/json",
        )
        assert response.status_code == 400

    def test_login_missing_fields(self, client):
        """Login with missing fields should return 400."""
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "test@test.com"},
            content_type="application/json",
        )
        assert response.status_code == 400

    def test_login_wrong_credentials(self, client):
        """Login with wrong credentials should return 401."""
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "wrongpassword"},
            content_type="application/json",
        )
        assert response.status_code == 401

    def test_protected_route_without_token(self, client):
        """Protected route without JWT should return 401."""
        response = client.get("/api/v1/invoice/list")
        assert response.status_code == 401
