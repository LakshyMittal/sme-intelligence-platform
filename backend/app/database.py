"""
Database — MongoDB Atlas connection using PyMongo.
Provides a global `db` object used across all models.
"""
from flask import current_app
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure

_client = None
_db = None


def init_db(app):
    """Initialize MongoDB connection when Flask app starts."""
    global _client, _db

    uri = app.config["MONGODB_URI"]
    db_name = app.config["MONGODB_DB_NAME"]

    try:
        _client = MongoClient(uri, serverSelectionTimeoutMS=5000)
        # Test connection
        _client.admin.command("ping")
        _db = _client[db_name]

        # Create indexes
        _create_indexes(_db)

        print(f"✅ MongoDB connected: {db_name}")
    except ConnectionFailure as e:
        print(f"❌ MongoDB connection failed: {e}")
        raise


def get_db():
    """Get the database instance. Call this inside route handlers."""
    global _db
    if _db is None:
        raise RuntimeError("Database not initialized. Call init_db(app) first.")
    return _db


def _create_indexes(db):
    """Create indexes for performance and uniqueness constraints."""
    # Users — unique email
    db.users.create_index("email", unique=True)
    db.users.create_index("created_at")

    # Invoices — fast lookup by user and date
    db.invoices.create_index("user_id")
    db.invoices.create_index("created_at")
    db.invoices.create_index([("user_id", 1), ("created_at", -1)])

    # Suppliers — unique GSTIN
    db.suppliers.create_index("gstin", unique=True)
    db.suppliers.create_index("last_verified")

    # Milestones
    db.milestones.create_index("user_id")
    db.milestones.create_index("project_id")

    print("✅ MongoDB indexes created")
