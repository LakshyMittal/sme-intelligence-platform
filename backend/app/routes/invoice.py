"""
Invoice Routes
POST /api/v1/invoice/parse      — Parse invoice from image or text
GET  /api/v1/invoice/list       — List user's invoices (paginated)
GET  /api/v1/invoice/<id>       — Get single invoice
GET  /api/v1/invoice/<id>/pdf   — Download PDF report
DELETE /api/v1/invoice/<id>     — Delete invoice
"""
import base64
from datetime import datetime, timezone

from bson import ObjectId
from flask import Blueprint, request, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.chains.invoice_chain import run_invoice_extraction_chain
from app.database import get_db
from app.services.invoice_service import (
    check_duplicate,
    generate_invoice_pdf,
    save_invoice,
)
from app.utils.response import error_response, success_response

invoice_bp = Blueprint("invoice", __name__)

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/jpg"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB


@invoice_bp.route("/parse", methods=["POST"])
@jwt_required()
def parse_invoice():
    """
    Parse an invoice from an uploaded image or plain text.
    Accepts: multipart/form-data with 'file' OR JSON with 'text' field.
    """
    user_id = get_jwt_identity()
    db = get_db()

    # Get user's GSTIN for context (optional)
    user = db.users.find_one({"_id": ObjectId(user_id)})
    user_gstin = user.get("gstin") if user else None

    content = None
    is_image = False

    # --- Handle file upload ---
    if "file" in request.files:
        file = request.files["file"]

        if file.filename == "":
            return error_response("No file selected")

        # Validate file type
        if file.content_type not in ALLOWED_IMAGE_TYPES:
            return error_response(
                f"Invalid file type: {file.content_type}. Accepted: JPG, PNG"
            )

        # Validate file size
        file_bytes = file.read()
        if len(file_bytes) > MAX_FILE_SIZE:
            return error_response("File size exceeds 10MB limit")

        # Convert to base64 for OpenAI vision API
        content = base64.b64encode(file_bytes).decode("utf-8")
        is_image = True

    # --- Handle text input ---
    elif request.is_json:
        data = request.get_json()
        text = data.get("text", "").strip()
        if not text:
            return error_response("'text' field is required when not uploading a file")
        if len(text) < 20:
            return error_response("Text too short to be a valid invoice")
        content = text
        is_image = False

    else:
        return error_response(
            "Send either a file upload (multipart) or JSON with 'text' field"
        )

    # --- Run AI extraction chain ---
    try:
        result = run_invoice_extraction_chain(content, is_image=is_image)
    except Exception as e:
        return error_response(f"AI extraction failed: {str(e)}", 500)

    if not result["success"]:
        return error_response(result.get("error", "Extraction failed"), 422)

    extracted = result["data"]
    confidence = result["confidence"]

    # --- Duplicate detection ---
    is_duplicate = check_duplicate(db, user_id, extracted)

    # --- Save to MongoDB ---
    invoice_id = save_invoice(
        db,
        user_id=user_id,
        extracted=extracted,
        confidence=confidence,
        is_duplicate=is_duplicate,
        input_type="image" if is_image else "text",
    )

    return success_response(
        {
            "invoice_id": invoice_id,
            "extracted": extracted,
            "confidence": confidence,
            "is_duplicate": is_duplicate,
        },
        200,
        "Invoice parsed successfully",
    )


@invoice_bp.route("/list", methods=["GET"])
@jwt_required()
def list_invoices():
    """List invoices for the current user with pagination and filtering."""
    user_id = get_jwt_identity()
    db = get_db()

    # Pagination
    page = max(1, int(request.args.get("page", 1)))
    limit = min(50, int(request.args.get("limit", 20)))
    skip = (page - 1) * limit

    # Build filter
    query = {"user_id": user_id}

    if vendor := request.args.get("vendor"):
        query["extracted.vendor_name"] = {"$regex": vendor, "$options": "i"}

    # Fetch
    total = db.invoices.count_documents(query)
    invoices = list(
        db.invoices.find(query)
        .sort("created_at", -1)
        .skip(skip)
        .limit(limit)
    )

    # Serialize
    for inv in invoices:
        inv["_id"] = str(inv["_id"])
        inv["created_at"] = inv["created_at"].isoformat()

    return success_response(
        {"invoices": invoices, "total": total, "page": page, "limit": limit}
    )


@invoice_bp.route("/<invoice_id>", methods=["GET"])
@jwt_required()
def get_invoice(invoice_id):
    """Get a single invoice by ID."""
    user_id = get_jwt_identity()
    db = get_db()

    try:
        invoice = db.invoices.find_one(
            {"_id": ObjectId(invoice_id), "user_id": user_id}
        )
    except Exception:
        return error_response("Invalid invoice ID", 400)

    if not invoice:
        return error_response("Invoice not found", 404)

    invoice["_id"] = str(invoice["_id"])
    invoice["created_at"] = invoice["created_at"].isoformat()

    return success_response(invoice)


@invoice_bp.route("/<invoice_id>/pdf", methods=["GET"])
@jwt_required()
def download_invoice_pdf(invoice_id):
    """Generate and download a GST-compliant PDF for an invoice."""
    user_id = get_jwt_identity()
    db = get_db()

    try:
        invoice = db.invoices.find_one(
            {"_id": ObjectId(invoice_id), "user_id": user_id}
        )
    except Exception:
        return error_response("Invalid invoice ID", 400)

    if not invoice:
        return error_response("Invoice not found", 404)

    pdf_buffer = generate_invoice_pdf(invoice)

    return send_file(
        pdf_buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"invoice_{invoice_id}.pdf",
    )


@invoice_bp.route("/<invoice_id>", methods=["DELETE"])
@jwt_required()
def delete_invoice(invoice_id):
    """Delete an invoice record."""
    user_id = get_jwt_identity()
    db = get_db()

    try:
        result = db.invoices.delete_one(
            {"_id": ObjectId(invoice_id), "user_id": user_id}
        )
    except Exception:
        return error_response("Invalid invoice ID", 400)

    if result.deleted_count == 0:
        return error_response("Invoice not found", 404)

    return success_response(None, 204, "Invoice deleted")
