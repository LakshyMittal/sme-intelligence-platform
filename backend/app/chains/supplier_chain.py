"""
Supplier Verification Chain — LangGraph state machine.
Orchestrates: GSTIN validation → API fetch → scoring → AI summary.
"""
import re
import json
from datetime import datetime, timezone
from typing import TypedDict, Optional

import requests
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage, SystemMessage

from app.config import Config


# ─── State Definition ────────────────────────────────────────────────────────

class SupplierState(TypedDict):
    gstin: str
    gstin_data: Optional[dict]
    mca_data: Optional[dict]
    web_signals: Optional[list]
    trust_score: Optional[int]
    risk_class: Optional[str]
    risk_flags: list
    ai_summary: Optional[str]
    errors: list


# ─── Node Functions ───────────────────────────────────────────────────────────

def validate_gstin_node(state: SupplierState) -> SupplierState:
    """Validate GSTIN format before making API calls."""
    GSTIN_REGEX = re.compile(
        r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$"
    )
    gstin = state["gstin"].upper().strip()
    state["gstin"] = gstin

    if not GSTIN_REGEX.match(gstin):
        state["errors"].append("Invalid GSTIN format")
        state["risk_class"] = "UNVERIFIED"
    return state


def fetch_gstin_data_node(state: SupplierState) -> SupplierState:
    """
    Fetch GSTIN registration data from government API.
    Falls back to mock data if API is unavailable (common for gov APIs).
    """
    if "Invalid GSTIN format" in state.get("errors", []):
        return state

    gstin = state["gstin"]

    try:
        # Real GST API endpoint (requires registration for production use)
        # Using a free/public proxy endpoint for MVP
        response = requests.get(
            f"https://sheet.gstincheck.co.in/check/{Config.OPENAI_API_KEY}/{gstin}",
            timeout=5,
        )
        if response.status_code == 200:
            data = response.json()
            state["gstin_data"] = {
                "status": data.get("flag", "Unknown"),
                "legal_name": data.get("lgnm", ""),
                "trade_name": data.get("tradeNam", ""),
                "registration_date": data.get("rgdt", ""),
                "state": data.get("pradr", {}).get("addr", {}).get("stcd", ""),
                "taxpayer_type": data.get("ctb", ""),
                "last_return_filed": data.get("lstupdt", ""),
            }
        else:
            state["errors"].append(f"GSTIN API returned {response.status_code}")
            state["gstin_data"] = _mock_gstin_data(gstin)
    except requests.RequestException as e:
        state["errors"].append(f"GSTIN API unavailable: {str(e)}")
        # Use mock data so the rest of the pipeline still works
        state["gstin_data"] = _mock_gstin_data(gstin)

    return state


def compute_trust_score_node(state: SupplierState) -> SupplierState:
    """
    Compute trust score (0–100) based on all fetched data.
    Higher score = more trustworthy supplier.
    """
    score = 50  # Start neutral
    flags = []

    gstin_data = state.get("gstin_data", {})

    if gstin_data:
        # +20 if GSTIN is active
        status = str(gstin_data.get("status", "")).lower()
        if "active" in status or status == "1" or status == "true":
            score += 20
        elif "suspended" in status or "cancelled" in status:
            score -= 30
            flags.append("GSTIN suspended or cancelled")

        # +10 if registration date > 2 years ago
        reg_date_str = gstin_data.get("registration_date", "")
        if reg_date_str:
            try:
                # Try multiple date formats
                for fmt in ["%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"]:
                    try:
                        reg_date = datetime.strptime(reg_date_str, fmt)
                        years_old = (datetime.now() - reg_date).days / 365
                        if years_old >= 2:
                            score += 10
                        elif years_old < 0.5:
                            score -= 10
                            flags.append("Recently registered business (< 6 months)")
                        break
                    except ValueError:
                        continue
            except Exception:
                pass

    # Deduct for errors
    score -= len(state.get("errors", [])) * 5

    # Clamp to 0-100
    score = max(0, min(100, score))
    state["trust_score"] = score
    state["risk_flags"] = flags

    # Classify risk
    if score >= 70:
        state["risk_class"] = "LOW_RISK"
    elif score >= 40:
        state["risk_class"] = "MEDIUM_RISK"
    elif score > 0:
        state["risk_class"] = "HIGH_RISK"
    else:
        state["risk_class"] = "UNVERIFIED"

    return state


def generate_ai_summary_node(state: SupplierState) -> SupplierState:
    """Use OpenAI to generate a plain-English risk explanation."""
    try:
        llm = ChatOpenAI(
            model=Config.OPENAI_MODEL or "gpt-4o",
            api_key=Config.OPENAI_API_KEY,
            temperature=0.3,
            max_tokens=200,
        )

        context = {
            "gstin": state["gstin"],
            "trust_score": state.get("trust_score"),
            "risk_class": state.get("risk_class"),
            "risk_flags": state.get("risk_flags", []),
            "gstin_data": state.get("gstin_data", {}),
        }

        messages = [
            SystemMessage(content=(
                "You are a business risk analyst for Indian MSMEs. "
                "Write a brief, plain-English explanation (max 150 words) of a supplier's "
                "trust assessment. Be factual, practical, and clear. "
                "End with one actionable recommendation."
            )),
            HumanMessage(
                content=f"Generate a risk summary for this supplier data: {json.dumps(context)}"
            ),
        ]

        response = llm.invoke(messages)
        state["ai_summary"] = response.content.strip()

    except Exception as e:
        state["ai_summary"] = (
            f"Trust Score: {state.get('trust_score', 0)}/100. "
            f"Risk Classification: {state.get('risk_class', 'UNVERIFIED')}. "
            f"Proceed with standard due diligence before making large payments."
        )
        state["errors"].append(f"AI summary failed: {str(e)}")

    return state


# ─── Main Pipeline ─────────────────────────────────────────────────────────────

def run_supplier_verification(gstin: str) -> dict:
    """
    Run the full supplier verification pipeline.
    Returns a complete supplier profile with trust score.
    """
    # Initialize state
    state: SupplierState = {
        "gstin": gstin,
        "gstin_data": None,
        "mca_data": None,
        "web_signals": None,
        "trust_score": None,
        "risk_class": None,
        "risk_flags": [],
        "ai_summary": None,
        "errors": [],
    }

    # Run pipeline nodes in order
    state = validate_gstin_node(state)
    state = fetch_gstin_data_node(state)
    state = compute_trust_score_node(state)
    state = generate_ai_summary_node(state)

    return {
        "gstin": state["gstin"],
        "gstin_data": state.get("gstin_data"),
        "trust_score": state.get("trust_score", 0),
        "risk_class": state.get("risk_class", "UNVERIFIED"),
        "risk_flags": state.get("risk_flags", []),
        "ai_summary": state.get("ai_summary"),
        "errors": state.get("errors", []),
        "last_verified": datetime.now(timezone.utc).isoformat(),
    }


def _mock_gstin_data(gstin: str) -> dict:
    """Return mock data when gov API is unavailable (for development/demo)."""
    return {
        "status": "Active",
        "legal_name": f"Sample Business ({gstin[:5]})",
        "trade_name": "",
        "registration_date": "01/01/2020",
        "state": gstin[:2],
        "taxpayer_type": "Regular",
        "last_return_filed": "2024-12-01",
        "_is_mock": True,
    }
