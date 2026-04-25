"""
Supplier Service — PDF generation for due diligence reports.
"""
import io
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer


RISK_COLORS = {
    "LOW_RISK": "#27ae60",
    "MEDIUM_RISK": "#f39c12",
    "HIGH_RISK": "#e74c3c",
    "UNVERIFIED": "#95a5a6",
}


def generate_supplier_pdf(supplier: dict) -> io.BytesIO:
    """Generate a one-page Supplier Due Diligence PDF report."""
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

    # Title
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=colors.HexColor("#1a1a2e"),
        spaceAfter=4,
    )
    elements.append(Paragraph("Supplier Due Diligence Report", title_style))
    elements.append(Paragraph(
        f"Generated: {datetime.now().strftime('%d %B %Y, %I:%M %p')} | Powered by SME Intelligence Platform",
        styles["Normal"]
    ))
    elements.append(Spacer(1, 6 * mm))

    # Trust Score Banner
    score = supplier.get("trust_score", 0)
    risk_class = supplier.get("risk_class", "UNVERIFIED")
    risk_color = RISK_COLORS.get(risk_class, "#95a5a6")

    score_data = [
        [f"Trust Score: {score}/100", f"Classification: {risk_class.replace('_', ' ')}"]
    ]
    score_table = Table(score_data, colWidths=[85 * mm, 85 * mm])
    score_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), colors.HexColor("#1a1a2e")),
        ("BACKGROUND", (1, 0), (1, 0), colors.HexColor(risk_color)),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 14),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("PADDING", (0, 0), (-1, -1), 10),
    ]))
    elements.append(score_table)
    elements.append(Spacer(1, 6 * mm))

    # GSTIN Info
    gstin_data = supplier.get("gstin_data", {}) or {}
    info_data = [
        ["Field", "Value"],
        ["GSTIN", supplier.get("gstin", "—")],
        ["Legal Name", gstin_data.get("legal_name", "—")],
        ["Trade Name", gstin_data.get("trade_name", "—") or "—"],
        ["Registration Date", gstin_data.get("registration_date", "—")],
        ["Status", gstin_data.get("status", "—")],
        ["Taxpayer Type", gstin_data.get("taxpayer_type", "—")],
        ["Last Return Filed", gstin_data.get("last_return_filed", "—")],
    ]

    info_table = Table(info_data, colWidths=[60 * mm, 110 * mm])
    info_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#16213e")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f5")]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#dddddd")),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(Paragraph("GSTIN & Business Information", styles["Heading2"]))
    elements.append(Spacer(1, 2 * mm))
    elements.append(info_table)
    elements.append(Spacer(1, 6 * mm))

    # Risk Flags
    flags = supplier.get("risk_flags", [])
    elements.append(Paragraph("Risk Flags", styles["Heading2"]))
    elements.append(Spacer(1, 2 * mm))
    if flags:
        for flag in flags:
            elements.append(Paragraph(f"⚠ {flag}", styles["Normal"]))
    else:
        elements.append(Paragraph("✓ No significant risk flags detected", styles["Normal"]))
    elements.append(Spacer(1, 6 * mm))

    # AI Summary
    elements.append(Paragraph("AI Risk Assessment", styles["Heading2"]))
    elements.append(Spacer(1, 2 * mm))
    summary = supplier.get("ai_summary", "No AI summary available.")
    summary_style = ParagraphStyle(
        "Summary",
        parent=styles["Normal"],
        borderColor=colors.HexColor("#3498db"),
        borderWidth=1,
        borderPadding=8,
        backColor=colors.HexColor("#eaf4fb"),
        fontSize=10,
    )
    elements.append(Paragraph(summary, summary_style))

    doc.build(elements)
    buffer.seek(0)
    return buffer
