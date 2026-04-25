"""
Invoice Service — business logic for invoice operations.
Handles: saving to DB, duplicate detection, PDF generation.
"""
import io
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer


def save_invoice(db, user_id: str, extracted: dict, confidence: float,
                 is_duplicate: bool, input_type: str) -> str:
    """Save extracted invoice data to MongoDB. Returns the new invoice ID."""
    doc = {
        "user_id": user_id,
        "input_type": input_type,
        "extracted": extracted,
        "extraction_confidence": confidence,
        "is_duplicate": is_duplicate,
        "created_at": datetime.now(timezone.utc),
    }
    result = db.invoices.insert_one(doc)
    return str(result.inserted_id)


def check_duplicate(db, user_id: str, extracted: dict) -> bool:
    """
    Check if a similar invoice already exists for this user.
    Matches on: vendor_gstin + invoice_date + grand_total (within ±1 rupee).
    Returns True if duplicate detected.
    """
    vendor_gstin = extracted.get("vendor_gstin")
    invoice_date = extracted.get("invoice_date")
    grand_total = extracted.get("grand_total")

    # Need at least 2 matching fields
    if not grand_total:
        return False

    query = {"user_id": user_id}
    conditions = []

    if vendor_gstin:
        conditions.append({"extracted.vendor_gstin": vendor_gstin})
    if invoice_date:
        conditions.append({"extracted.invoice_date": invoice_date})
    if grand_total:
        conditions.append({
            "extracted.grand_total": {
                "$gte": grand_total - 1,
                "$lte": grand_total + 1,
            }
        })

    if len(conditions) >= 2:
        query["$and"] = conditions
        existing = db.invoices.find_one(query)
        return existing is not None

    return False


def generate_invoice_pdf(invoice: dict) -> io.BytesIO:
    """
    Generate a GST-compliant PDF summary for an invoice.
    Returns a BytesIO buffer ready for streaming.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    styles = getSampleStyleSheet()
    elements = []

    # --- Title ---
    title_style = ParagraphStyle(
        "Title",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#1a1a2e"),
        spaceAfter=6,
    )
    elements.append(Paragraph("GST Invoice Summary", title_style))
    elements.append(Paragraph(
        f"Generated: {datetime.now().strftime('%d %B %Y, %I:%M %p')}",
        styles["Normal"]
    ))
    elements.append(Spacer(1, 8 * mm))

    extracted = invoice.get("extracted", {})

    # --- Vendor & Invoice Details ---
    header_data = [
        ["Field", "Value"],
        ["Vendor Name", extracted.get("vendor_name") or "—"],
        ["Vendor GSTIN", extracted.get("vendor_gstin") or "—"],
        ["Invoice Number", extracted.get("invoice_number") or "—"],
        ["Invoice Date", extracted.get("invoice_date") or "—"],
        ["Buyer Name", extracted.get("buyer_name") or "—"],
        ["Buyer GSTIN", extracted.get("buyer_gstin") or "—"],
    ]

    header_table = Table(header_data, colWidths=[60 * mm, 110 * mm])
    header_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a1a2e")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f5")]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dddddd")),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(header_table)
    elements.append(Spacer(1, 6 * mm))

    # --- Line Items ---
    line_items = extracted.get("line_items", [])
    if line_items:
        elements.append(Paragraph("Line Items", styles["Heading2"]))
        elements.append(Spacer(1, 3 * mm))

        item_data = [["Description", "Qty", "Unit Price", "GST%", "GST Amt", "Total"]]
        for item in line_items:
            item_data.append([
                str(item.get("description", ""))[:40],
                str(item.get("quantity", "")),
                f"₹{item.get('unit_price', 0):,.2f}",
                f"{item.get('gst_rate', 0)}%",
                f"₹{item.get('gst_amount', 0):,.2f}",
                f"₹{item.get('total', 0):,.2f}",
            ])

        item_table = Table(
            item_data,
            colWidths=[55 * mm, 18 * mm, 28 * mm, 18 * mm, 22 * mm, 28 * mm]
        )
        item_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#16213e")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f5")]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dddddd")),
            ("PADDING", (0, 0), (-1, -1), 5),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ]))
        elements.append(item_table)
        elements.append(Spacer(1, 6 * mm))

    # --- GST Summary ---
    elements.append(Paragraph("GST Summary", styles["Heading2"]))
    elements.append(Spacer(1, 3 * mm))

    summary_data = [
        ["Component", "Amount (₹)"],
        ["Subtotal (Pre-Tax)", f"₹{extracted.get('subtotal', 0) or 0:,.2f}"],
        ["CGST", f"₹{extracted.get('cgst', 0) or 0:,.2f}"],
        ["SGST", f"₹{extracted.get('sgst', 0) or 0:,.2f}"],
        ["IGST", f"₹{extracted.get('igst', 0) or 0:,.2f}"],
        ["Grand Total", f"₹{extracted.get('grand_total', 0) or 0:,.2f}"],
    ]

    summary_table = Table(summary_data, colWidths=[100 * mm, 70 * mm])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a1a2e")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#e8f4fd")),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#f5f5f5")]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dddddd")),
        ("PADDING", (0, 0), (-1, -1), 7),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
    ]))
    elements.append(summary_table)

    # --- Confidence ---
    confidence = invoice.get("extraction_confidence", 0)
    confidence_pct = int(confidence * 100)
    conf_color = "#2ecc71" if confidence >= 0.9 else "#f39c12" if confidence >= 0.7 else "#e74c3c"
    elements.append(Spacer(1, 6 * mm))
    elements.append(Paragraph(
        f'<font color="{conf_color}">AI Extraction Confidence: {confidence_pct}%</font>',
        styles["Normal"]
    ))

    doc.build(elements)
    buffer.seek(0)
    return buffer
