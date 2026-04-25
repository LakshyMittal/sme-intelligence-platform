"""
Pytest configuration — shared fixtures.
"""
import pytest
from app import create_app


@pytest.fixture(scope="session")
def app():
    app = create_app({
        "TESTING": True,
        "MONGODB_DB_NAME": "sme_platform_test",
        "JWT_SECRET_KEY": "test-jwt-secret",
        "SECRET_KEY": "test-secret",
    })
    yield app


@pytest.fixture(scope="session")
def client(app):
    return app.test_client()
