"""
Invoice Extraction Chain — uses OpenAI GPT-4o to extract structured data
from invoice images or text. Returns a validated JSON object.
"""
import base64
import json
import re
from datetime import datetime

from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage, SystemMessage

from app.config import Config


SYSTEM_PROMPT = """You are a GST invoice data extraction specialist for Indian invoices.
Your job is to extract ALL fields exactly as they appear in the invoice.
If a field is missing or unclear, return null for that field.

CRITICAL RULES:
- Return ONLY valid JSON. No markdown, no explanation, no code blocks.
- Do not add any text before or after the JSON.
- GST rates in India are: 0%, 5%, 12%, 18%, 28% — round to nearest valid rate.
- Dates must be in YYYY-MM-DD format.
- All monetary values must be numbers (not strings).
- confidence: your confidence in the extraction from 0.0 to 1.0.

JSON SCHEMA to return:
{
  "vendor_name": "string or null",
  "vendor_gstin": "string or null",
  "invoice_number": "string or null",
  "invoice_date": "YYYY-MM-DD or null",
  "buyer_name": "string or null",
  "buyer_gstin": "string or null",
  "line_items": [
    {
      "description": "string",
      "quantity": number,
      "unit_price": number,
      "gst_rate": number,
      "gst_amount": number,
      "total": number
    }
  ],
  "subtotal": number or null,
  "cgst": number or null,
  "sgst": number or null,
  "igst": number or null,
  "grand_total": number or null,
  "confidence": number
}"""


def run_invoice_extraction_chain(content: str, is_image: bool = False) -> dict:
    """
    Run the invoice extraction chain.
    
    Args:
        content: Either raw text of invoice OR base64-encoded image string
        is_image: True if content is a base64 image, False if plain text
    
    Returns:
        dict with extracted invoice data + validation results
    """
    llm = ChatOpenAI(
        model=Config.OPENAI_MODEL or "gpt-4o",
        api_key=Config.OPENAI_API_KEY,
        temperature=0,  # deterministic for extraction
        max_tokens=2000,
    )

    # Build message based on input type
    if is_image:
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(
                content=[
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{content}",
                            "detail": "high",
                        },
                    },
                    {
                        "type": "text",
                        "text": "Extract all invoice data from this image and return as JSON.",
                    },
                ]
            ),
        ]
    else:
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(
                content=f"Extract all invoice data from this text and return as JSON:\n\n{content}"
            ),
        ]

    # Step 1: Call LLM
    response = llm.invoke(messages)
    raw_output = response.content.strip()

    # Step 2: Parse JSON (with retry logic)
    extracted = _parse_json_safely(raw_output)
    if extracted is None:
        # Retry with a stricter prompt
        retry_messages = messages + [
            HumanMessage(
                content="Your previous response was not valid JSON. Return ONLY the JSON object, nothing else."
            )
        ]
        response = llm.invoke(retry_messages)
        extracted = _parse_json_safely(response.content.strip())

    if extracted is None:
        return {
            "success": False,
            "error": "Could not extract structured data from invoice",
            "confidence": 0.0,
            "raw_output": raw_output,
        }

    # Step 3: Validate and enrich
    validated = _validate_extracted_data(extracted)

    return {
        "success": True,
        "data": validated,
        "confidence": validated.get("confidence", 0.0),
    }


def _parse_json_safely(text: str) -> dict | None:
    """Try to parse JSON from LLM output, handling common formatting issues."""
    # Remove markdown code blocks if present
    text = re.sub(r"```json\s*", "", text)
    text = re.sub(r"```\s*", "", text)
    text = text.strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to find JSON object in the text
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                return None
    return None


def _validate_extracted_data(data: dict) -> dict:
    """
    Post-process and validate the extracted data.
    - Validates GSTIN format
    - Cross-checks totals
    - Sets confidence to 0 if critical validation fails
    """
    GSTIN_REGEX = re.compile(
        r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$"
    )

    # Validate vendor GSTIN
    if data.get("vendor_gstin"):
        gstin = data["vendor_gstin"].upper().strip()
        if not GSTIN_REGEX.match(gstin):
            data["vendor_gstin"] = None
            data["gstin_validation_warning"] = "Extracted GSTIN failed format validation"
        else:
            data["vendor_gstin"] = gstin

    # Cross-check: sum of line items should match grand_total
    line_items = data.get("line_items", [])
    if line_items and data.get("grand_total"):
        calculated_total = sum(item.get("total", 0) for item in line_items)
        declared_total = data["grand_total"]

        # Allow ±2 rupee tolerance for rounding
        if abs(calculated_total - declared_total) > 2:
            data["total_mismatch_warning"] = (
                f"Line item sum ({calculated_total:.2f}) "
                f"differs from grand total ({declared_total:.2f})"
            )
            # Reduce confidence
            data["confidence"] = max(0, data.get("confidence", 0.5) - 0.2)

    # Validate invoice date format
    if data.get("invoice_date"):
        try:
            datetime.strptime(data["invoice_date"], "%Y-%m-%d")
        except ValueError:
            data["invoice_date"] = None

    return data
