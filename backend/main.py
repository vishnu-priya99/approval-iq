import os
import uuid
import logging
import difflib
from typing import Optional, Dict, Any
from fastapi import FastAPI, UploadFile, File, Form, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

import mock_data_store as ds
import gemini_service as gs

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("approval_iq")

app = FastAPI(title="ApprovalIQ API", description="Hackathon Demo API for ApprovalIQ Claim Pipeline")

# CORS middleware config
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Workspace directories
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
UPLOADS_DIR = os.path.join(STATIC_DIR, "uploads")

os.makedirs(UPLOADS_DIR, exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# Serve index.html on root
@app.get("/")
def read_index():
    index_path = os.path.join(STATIC_DIR, "index.html")
    if not os.path.exists(index_path):
        return JSONResponse(
            status_code=404,
            content={"message": "Frontend index.html not found. Run Step 5 of task to build frontend."}
        )
    return FileResponse(index_path)

# Custom Decision request schema
class DecisionRequest(BaseModel):
    decision: str  # Approve, Reject, Info
    comments: Optional[str] = ""

@app.post("/api/claim/upload")
async def upload_claim(
    employee_id: str = Form(...),
    claimed_category: str = Form(...),
    bill: UploadFile = File(...),
    x_gemini_api_key: Optional[str] = Header(None)
):
    """
    Executes the end-to-end 6-step agent verification pipeline.
    """
    logger.info(f"Processing claim upload for employee {employee_id}, category {claimed_category}")
    
    # Save uploaded file
    file_ext = os.path.splitext(bill.filename)[1] or ".png"
    unique_filename = f"{uuid.uuid4()}{file_ext}"
    file_path = os.path.join(UPLOADS_DIR, unique_filename)
    
    try:
        file_bytes = await bill.read()
        with open(file_path, "wb") as f:
            f.write(file_bytes)
    except Exception as e:
        logger.error(f"Failed to save file: {e}")
        raise HTTPException(status_code=500, detail="Failed to save uploaded document.")
        
    image_url = f"/static/uploads/{unique_filename}"
    
    import agents
    
    # Initialize the claim state and orchestrator
    state = agents.ClaimState(
        employee_id=employee_id,
        claimed_category=claimed_category,
        filename=bill.filename,
        file_bytes=file_bytes,
        mime_type=bill.content_type or "image/png",
        api_key=x_gemini_api_key
    )
    
    orchestrator = agents.AuditOrchestrator()
    orchestrator.audit(state)
    
    # Populate the claim record
    claim_id = f"CLM{uuid.uuid4().hex[:6].upper()}"
    new_claim = {
        "id": claim_id,
        "employee_id": state.employee_id,
        "employee_name": state.employee_name,
        "claimed_category": state.claimed_category,
        "claimed_amount": state.extracted_data.get("total_amount", 0.0),
        "image_url": image_url,
        "extracted_data": {
            "gstin": state.extracted_data.get("gstin"),
            "vendor_name": state.extracted_data.get("vendor_name", "Unknown Vendor"),
            "bill_date": state.extracted_data.get("bill_date", "N/A"),
            "total_amount": state.extracted_data.get("total_amount", 0.0),
            "category": state.extracted_data.get("category", state.claimed_category),
            "line_items": state.extracted_data.get("line_items", []),
            "taxes": state.extracted_data.get("taxes", {"cgst": 0.0, "sgst": 0.0, "igst": 0.0})
        },
        "checks_run": state.checks_run,
        "trust_score": state.trust_score,
        "ai_recommendation": state.ai_recommendation,
        "status": "APPROVED" if state.ai_recommendation == "AUTO_APPROVED" else "PENDING",
        "human_decision": "Approve" if state.ai_recommendation == "AUTO_APPROVED" else None,
        "human_comments": "Automatically approved by system rule engine." if state.ai_recommendation == "AUTO_APPROVED" else "",
        "reasoning_trail": state.reasoning_trail,
        "_mock_ai_mode": state.extracted_data.get("_mock_active", False)
    }
    
    # Persist claim
    ds.add_or_update_claim(new_claim)
    
    return new_claim

@app.get("/api/claims")
def get_claims():
    """
    Returns all processed claims from claims.json.
    """
    return ds.load_claims()

@app.post("/api/claim/{claim_id}/decision")
def submit_decision(claim_id: str, request: DecisionRequest):
    """
    Handles Human Gate decision updates.
    """
    claims = ds.load_claims()
    target_claim = None
    
    for c in claims:
        if c.get("id") == claim_id:
            target_claim = c
            break
            
    if not target_claim:
        raise HTTPException(status_code=404, detail="Claim record not found.")
        
    target_claim["human_decision"] = request.decision
    target_claim["human_comments"] = request.comments
    
    if request.decision == "Approve":
        target_claim["status"] = "APPROVED"
    elif request.decision == "Reject":
        target_claim["status"] = "REJECTED"
    else:
        target_claim["status"] = "INFO_REQUESTED"
        
    ds.add_or_update_claim(target_claim)
    return target_claim

@app.get("/api/dashboard/stats")
def get_dashboard_stats():
    """
    Returns statistical metrics for dashboard visuals.
    """
    claims = ds.load_claims()
    total = len(claims)
    
    if total == 0:
        return {
            "total_claims": 0,
            "auto_approve_rate": 0.0,
            "review_rate": 0.0,
            "flagged_claims_count": 0,
            "average_trust_score": 0.0,
            "gst_mismatch_count": 0
        }
        
    auto_approved = sum(1 for c in claims if c.get("ai_recommendation") == "AUTO_APPROVED")
    flagged = sum(1 for c in claims if c.get("ai_recommendation") == "FLAGGED")
    reviewed = total - auto_approved
    
    # Calculate average trust score
    avg_score = sum(c.get("trust_score", 0) for c in claims) / total
    
    # Count GST mismatches (where GST registration check failed but GST was present, or GST was missing)
    gst_mismatches = 0
    for c in claims:
        gst_check = c.get("checks_run", {}).get("gst_registry_check", {})
        if not gst_check.get("pass", False):
            gst_mismatches += 1
            
    return {
        "total_claims": total,
        "auto_approve_rate": round((auto_approved / total) * 100, 1),
        "review_rate": round((reviewed / total) * 100, 1),
        "flagged_claims_count": flagged,
        "average_trust_score": round(avg_score, 1),
        "gst_mismatch_count": gst_mismatches
    }

@app.get("/api/mock/data")
def get_mock_data():
    """
    Returns the JSON representation of registries, employees, and policies.
    """
    return {
        "registry": ds.load_gst_registry(),
        "employees": ds.load_employees(),
        "policy": ds.load_policy_rules()
    }

@app.post("/api/mock/data")
def update_mock_data(payload: Dict[str, Any]):
    """
    Allows visual configuration adjustments of the databases.
    """
    if "registry" in payload:
        ds.save_gst_registry(payload["registry"])
    if "employees" in payload:
        ds.save_employees(payload["employees"])
    if "policy" in payload:
        ds.save_policy_rules(payload["policy"])
    return {"status": "success", "message": "Configuration updated successfully."}

@app.post("/api/mock/reset")
def reset_all_claims():
    """
    Resets the claims.json file.
    """
    ds.reset_claims()
    return {"status": "success", "message": "Claims store cleared successfully."}
