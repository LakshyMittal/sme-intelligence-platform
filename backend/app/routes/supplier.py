"""
Supplier Routes
GET /api/v1/supplier/verify?gstin=...   — Run supplier verification
GET /api/v1/supplier/<gstin>            — Get cached supplier profile
GET /api/v1/supplier/<gstin>/pdf        — Download due diligence PDF
"""
import io
from datetime import datetime, timedelta, timezone

from flask import Blueprint, request, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.chains.supplier_chain import run_supplier_verification
from app.database import get_db
from app.services.supplier_service import generate_supplier_pdf
from app.utils.response import error_response, success_response
from app.utils.validators import validate_gstin, sanitize_gstin

supplier_bp = Blueprint("supplier", __name__)

CACHE_TTL_HOURS = 24  # Re-verify after 24 hours


@supplier_bp.route("/verify", methods=["GET"])
@jwt_required()
def verify_supplier():
    """
    Verify a supplier by GSTIN. Uses 24-hour cache to avoid repeated API calls.
    """
    gstin = request.args.get("gstin", "").strip().upper()

    if not gstin:
        return error_response("'gstin' query parameter is required")

    if not validate_gstin(gstin):
        return error_response(
            "Invalid GSTIN format. Must be 15 characters (e.g. 27AAPFU0939F1ZV)"
        )

    db = get_db()

    # Check cache (verified within last 24 hours)
    cutoff = datetime.now(timezone.utc) - timedelta(hours=CACHE_TTL_HOURS)
    cached = db.suppliers.find_one({
        "gstin": gstin,
        "last_verified": {"$gte": cutoff},
    })

    if cached:
        cached["_id"] = str(cached["_id"])
        cached["last_verified"] = cached["last_verified"].isoformat()
        cached["_from_cache"] = True
        return success_response(cached, message="Supplier profile loaded from cache")

    # Run fresh verification
    try:
        result = run_supplier_verification(gstin)
    except Exception as e:
        return error_response(f"Verification failed: {str(e)}", 500)

    # Save/update in MongoDB
    now = datetime.now(timezone.utc)
    db.suppliers.update_one(
        {"gstin": gstin},
        {
            "$set": {
                **result,
                "last_verified": now,
            }
        },
        upsert=True,
    )

    result["_from_cache"] = False
    return success_response(result, message="Supplier verification complete")


@supplier_bp.route("/<gstin>", methods=["GET"])
@jwt_required()
def get_supplier(gstin):
    """Get a cached supplier profile (no fresh verification)."""
    gstin = gstin.upper().strip()

    if not validate_gstin(gstin):
        return error_response("Invalid GSTIN format")

    db = get_db()
    supplier = db.suppliers.find_one({"gstin": gstin})

    if not supplier:
        return error_response(
            "Supplier not found. Use /verify?gstin=... to run verification first.", 404
        )

    supplier["_id"] = str(supplier["_id"])
    if isinstance(supplier.get("last_verified"), datetime):
        supplier["last_verified"] = supplier["last_verified"].isoformat()

    return success_response(supplier)


@supplier_bp.route("/<gstin>/pdf", methods=["GET"])
@jwt_required()
def download_supplier_pdf(gstin):
    """Download a due diligence PDF for a verified supplier."""
    gstin = gstin.upper().strip()

    if not validate_gstin(gstin):
        return error_response("Invalid GSTIN format")

    db = get_db()
    supplier = db.suppliers.find_one({"gstin": gstin})

    if not supplier:
        return error_response("Supplier not verified yet. Run /verify first.", 404)

    pdf_buffer = generate_supplier_pdf(supplier)

    return send_file(
        pdf_buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"supplier_due_diligence_{gstin}.pdf",
    )
