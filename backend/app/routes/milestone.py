"""
Milestone Routes
POST  /api/v1/milestone/create          — Parse contract + create milestone plan
GET   /api/v1/milestone/list            — List user's milestone projects
GET   /api/v1/milestone/<id>            — Get project milestones
PATCH /api/v1/milestone/<id>/approve    — Approve a milestone deliverable
POST  /api/v1/webhook/razorpay          — Handle Razorpay payment webhook
"""
import hashlib
import hmac
import json
from datetime import datetime, timezone

from bson import ObjectId
from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage, SystemMessage

from app.config import Config
from app.database import get_db
from app.utils.response import error_response, success_response

milestone_bp = Blueprint("milestone", __name__)


# ─── Contract Parsing Chain ────────────────────────────────────────────────────

def parse_contract_for_milestones(contract_text: str, total_value: float) -> list:
    """
    Use OpenAI to extract payment milestones from a contract/agreement.
    Returns a list of milestone dicts.
    """
    llm = ChatOpenAI(
        model=Config.OPENAI_MODEL or "gpt-4o",
        api_key=Config.OPENAI_API_KEY,
        temperature=0,
        max_tokens=1000,
    )

    system_prompt = """You are a contract analysis specialist.
Extract payment milestones from the given contract text.
Return ONLY a JSON array of milestone objects. No markdown, no explanation.

Each milestone object must have:
{
  "name": "milestone name (e.g. Project Kickoff, First Draft, Final Delivery)",
  "description": "brief description of deliverable",
  "percentage": number (% of total project value, all must sum to 100),
  "due_days": number (days from project start when this is due)
}

If no specific milestones are mentioned, create sensible defaults:
- 30% upfront, 40% midpoint, 30% on completion."""

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(
            content=f"Total project value: ₹{total_value}\n\nContract text:\n{contract_text}"
        ),
    ]

    response = llm.invoke(messages)
    raw = response.content.strip()

    # Clean up JSON
    import re
    raw = re.sub(r"```json\s*", "", raw)
    raw = re.sub(r"```\s*", "", raw)

    try:
        milestones = json.loads(raw)
        if not isinstance(milestones, list):
            raise ValueError("Expected a list")

        # Calculate actual amounts
        for m in milestones:
            m["amount"] = round(total_value * m.get("percentage", 0) / 100, 2)
            m["status"] = "pending"
            m["payment_link"] = None
            m["paid_at"] = None
            m["approved_at"] = None

        return milestones
    except Exception:
        # Default fallback milestones
        return [
            {
                "name": "Project Kickoff",
                "description": "Initial payment to start the project",
                "percentage": 30,
                "amount": round(total_value * 0.30, 2),
                "due_days": 0,
                "status": "pending",
                "payment_link": None,
                "paid_at": None,
                "approved_at": None,
            },
            {
                "name": "Midpoint Delivery",
                "description": "Payment upon completion of 50% of work",
                "percentage": 40,
                "amount": round(total_value * 0.40, 2),
                "due_days": 15,
                "status": "pending",
                "payment_link": None,
                "paid_at": None,
                "approved_at": None,
            },
            {
                "name": "Final Delivery",
                "description": "Final payment on project completion",
                "percentage": 30,
                "amount": round(total_value * 0.30, 2),
                "due_days": 30,
                "status": "pending",
                "payment_link": None,
                "paid_at": None,
                "approved_at": None,
            },
        ]


def create_razorpay_link(amount: float, description: str, project_id: str, milestone_index: int) -> str:
    """
    Create a Razorpay payment link for a milestone.
    Returns the payment link URL.
    NOTE: Requires Razorpay API keys in .env
    """
    try:
        import razorpay
        client = razorpay.Client(
            auth=(Config.RAZORPAY_KEY_ID, Config.RAZORPAY_KEY_SECRET)
        )

        link = client.payment_link.create({
            "amount": int(amount * 100),  # Razorpay uses paise (1 INR = 100 paise)
            "currency": "INR",
            "description": description,
            "reference_id": f"{project_id}_{milestone_index}",
            "notify": {"sms": True, "email": True},
            "reminder_enable": True,
        })

        return link.get("short_url", "")
    except Exception as e:
        # Return placeholder if Razorpay not configured
        return f"https://razorpay.com/payment-link/demo_{project_id}_{milestone_index}"


# ─── Routes ───────────────────────────────────────────────────────────────────

@milestone_bp.route("/create", methods=["POST"])
@jwt_required()
def create_milestone_plan():
    """Parse a contract and create a milestone payment plan."""
    user_id = get_jwt_identity()
    data = request.get_json()

    if not data:
        return error_response("Request body required")

    contract_text = data.get("contract_text", "").strip()
    total_value = data.get("total_value")
    freelancer_email = data.get("freelancer_email", "")
    project_name = data.get("project_name", "Untitled Project")

    if not contract_text:
        return error_response("'contract_text' is required")
    if not total_value or float(total_value) <= 0:
        return error_response("'total_value' must be a positive number")

    total_value = float(total_value)

    # Parse milestones from contract
    try:
        milestones = parse_contract_for_milestones(contract_text, total_value)
    except Exception as e:
        return error_response(f"Contract parsing failed: {str(e)}", 500)

    # Create project document
    db = get_db()
    project = {
        "user_id": user_id,
        "project_name": project_name,
        "freelancer_email": freelancer_email,
        "total_value": total_value,
        "contract_text": contract_text[:2000],  # Store first 2000 chars
        "milestones": milestones,
        "status": "active",
        "created_at": datetime.now(timezone.utc),
    }

    result = db.milestone_projects.insert_one(project)
    project_id = str(result.inserted_id)

    # Generate Razorpay payment links for each milestone
    for i, milestone in enumerate(milestones):
        payment_link = create_razorpay_link(
            amount=milestone["amount"],
            description=f"{project_name} — {milestone['name']}",
            project_id=project_id,
            milestone_index=i,
        )
        milestones[i]["payment_link"] = payment_link

    # Update with payment links
    db.milestone_projects.update_one(
        {"_id": result.inserted_id},
        {"$set": {"milestones": milestones}},
    )

    return success_response(
        {
            "project_id": project_id,
            "project_name": project_name,
            "total_value": total_value,
            "milestones": milestones,
        },
        201,
        "Milestone plan created successfully",
    )


@milestone_bp.route("/list", methods=["GET"])
@jwt_required()
def list_projects():
    """List all milestone projects for current user."""
    user_id = get_jwt_identity()
    db = get_db()

    projects = list(
        db.milestone_projects.find({"user_id": user_id}).sort("created_at", -1).limit(20)
    )

    for p in projects:
        p["_id"] = str(p["_id"])
        p["created_at"] = p["created_at"].isoformat()

    return success_response({"projects": projects, "total": len(projects)})


@milestone_bp.route("/<project_id>", methods=["GET"])
@jwt_required()
def get_project(project_id):
    """Get a single milestone project."""
    user_id = get_jwt_identity()
    db = get_db()

    try:
        project = db.milestone_projects.find_one(
            {"_id": ObjectId(project_id), "user_id": user_id}
        )
    except Exception:
        return error_response("Invalid project ID", 400)

    if not project:
        return error_response("Project not found", 404)

    project["_id"] = str(project["_id"])
    project["created_at"] = project["created_at"].isoformat()

    return success_response(project)


@milestone_bp.route("/<project_id>/approve/<int:milestone_index>", methods=["PATCH"])
@jwt_required()
def approve_milestone(project_id, milestone_index):
    """Mark a milestone deliverable as approved."""
    user_id = get_jwt_identity()
    db = get_db()

    try:
        project = db.milestone_projects.find_one(
            {"_id": ObjectId(project_id), "user_id": user_id}
        )
    except Exception:
        return error_response("Invalid project ID", 400)

    if not project:
        return error_response("Project not found", 404)

    milestones = project.get("milestones", [])
    if milestone_index >= len(milestones):
        return error_response("Invalid milestone index", 400)

    # Update milestone status
    milestones[milestone_index]["status"] = "approved"
    milestones[milestone_index]["approved_at"] = datetime.now(timezone.utc).isoformat()

    db.milestone_projects.update_one(
        {"_id": ObjectId(project_id)},
        {"$set": {"milestones": milestones}},
    )

    return success_response(
        {"milestone": milestones[milestone_index]},
        message="Milestone approved",
    )


@milestone_bp.route("/webhook/razorpay", methods=["POST"])
def razorpay_webhook():
    """Handle Razorpay payment webhook events."""
    # Verify webhook signature
    payload = request.get_data(as_text=True)
    signature = request.headers.get("X-Razorpay-Signature", "")
    webhook_secret = Config.RAZORPAY_WEBHOOK_SECRET or ""

    expected_signature = hmac.new(
        webhook_secret.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected_signature, signature):
        return error_response("Invalid webhook signature", 400)

    event = request.get_json()
    event_type = event.get("event", "")

    if event_type == "payment_link.paid":
        payment_data = event.get("payload", {}).get("payment_link", {}).get("entity", {})
        reference_id = payment_data.get("reference_id", "")

        if "_" in reference_id:
            parts = reference_id.rsplit("_", 1)
            project_id = parts[0]
            milestone_index = int(parts[1])

            db = get_db()
            try:
                project = db.milestone_projects.find_one({"_id": ObjectId(project_id)})
                if project:
                    milestones = project.get("milestones", [])
                    if milestone_index < len(milestones):
                        milestones[milestone_index]["status"] = "paid"
                        milestones[milestone_index]["paid_at"] = datetime.now(timezone.utc).isoformat()
                        db.milestone_projects.update_one(
                            {"_id": ObjectId(project_id)},
                            {"$set": {"milestones": milestones}},
                        )
            except Exception:
                pass

    return {"success": True}, 200
