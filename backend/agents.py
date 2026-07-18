import logging
import difflib
from typing import Dict, Any, Optional, List
import mock_data_store as ds
import gemini_service as gs

logger = logging.getLogger("approval_iq.agents")

class ClaimState:
    """
    Maintains the shared state of a claim being processed by the multi-agent system.
    """
    def __init__(self, employee_id: str, claimed_category: str, filename: str, file_bytes: bytes, mime_type: str, api_key: Optional[str] = None):
        self.employee_id = employee_id
        self.claimed_category = claimed_category
        self.filename = filename
        self.file_bytes = file_bytes
        self.mime_type = mime_type
        self.api_key = api_key
        
        # Extracted data from the bill
        self.extracted_data: Dict[str, Any] = {}
        
        # Check outcomes populated by evaluation agents
        self.checks_run: Dict[str, Dict[str, Any]] = {}
        
        # Aggregated scores
        self.trust_score: int = 0
        self.ai_recommendation: str = "PENDING"
        self.status: str = "PENDING"
        self.reasoning_trail: str = ""
        self.employee_name: str = "Unknown"

class Agent:
    """
    Base Agent class defining interface and logging utilities.
    """
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
        
    def execute(self, state: ClaimState) -> None:
        raise NotImplementedError("Each agent must implement the execute method.")

class BillExtractionAgent(Agent):
    """
    Cognitive Vision Agent responsible for reading document images, 
    understanding text layout, and parsing key value attributes.
    """
    def __init__(self):
        super().__init__(
            name="Bill OCR & Parsing Agent",
            description="Uses Gemini Vision models to read receipt contents and structure items/taxes."
        )
        
    def execute(self, state: ClaimState) -> None:
        logger.info(f"[{self.name}] starting extraction of {state.filename}")
        extracted = gs.extract_receipt_details(
            image_bytes=state.file_bytes,
            mime_type=state.mime_type,
            api_key=state.api_key,
            filename=state.filename,
            claimed_category=state.claimed_category
        )
        state.extracted_data = extracted
        logger.info(f"[{self.name}] successfully extracted vendor: {extracted.get('vendor_name')}")

class ProviderVerificationAgent(Agent):
    """
    Compliance Agent responsible for looking up registration registries,
    evaluating active license status, and calculating name similarity scores.
    """
    def __init__(self):
        super().__init__(
            name="Provider Verification Agent",
            description="Verifies business legitimacy and registration credentials against GST records."
        )
        
    def execute(self, state: ClaimState) -> None:
        gstin = state.extracted_data.get("gstin")
        vendor_name = state.extracted_data.get("vendor_name", "Unknown Vendor")
        
        gst_registry = ds.load_gst_registry()
        gst_match = None
        
        if gstin:
            for entry in gst_registry:
                if entry.get("gstin", "").upper().strip() == gstin.upper().strip():
                    gst_match = entry
                    break
                    
        gst_registered_pass = gst_match is not None
        gst_active_pass = gst_match is not None and gst_match.get("status") == "valid"
        
        # Vendor Name Match Check (fuzzy match similarity >= 0.6)
        vendor_name_match_pass = False
        name_similarity = 0.0
        if gst_match:
            registered_name = gst_match.get("vendor_name", "")
            name_similarity = difflib.SequenceMatcher(
                None, 
                registered_name.lower().strip(), 
                vendor_name.lower().strip()
            ).ratio()
            vendor_name_match_pass = name_similarity >= 0.6
            
        # Category Compatibility Check
        category_match_pass = False
        if gst_match:
            registered_category = gst_match.get("registered_category", "")
            category_match_pass = registered_category.lower().strip() == state.claimed_category.lower().strip()
            
        # Compile explanations
        gst_reg_explanation = f"GSTIN '{gstin}' is successfully registered to '{gst_match.get('vendor_name') if gst_match else ''}'." if gst_registered_pass else f"GSTIN '{gstin or 'MISSING'}' not found in the official registry."
        gst_active_explanation = f"GSTIN is active and verified." if gst_active_pass else (f"Vendor status is SUSPENDED." if gst_match and gst_match.get("status") == "suspended" else "GST registration invalid or missing.")
        vendor_name_explanation = f"Name match verified (similarity: {int(name_similarity * 100)}%)." if vendor_name_match_pass else (f"Mismatched vendor name (Bill: '{vendor_name}', Registry: '{gst_match.get('vendor_name') if gst_match else 'None'}')." if gst_match else "Cannot verify vendor name without a valid GSTIN.")
        category_match_explanation = f"Claimed category matches registered category." if category_match_pass else (f"Category discrepancy: Vendor registered for '{gst_match.get('registered_category') if gst_match else 'None'}' but claimed as '{state.claimed_category}'." if gst_match else "Category validation failed (invalid GSTIN).")
        
        # Original Score allocation:
        score_gstin = 30 if (gst_registered_pass and gst_active_pass) else 0
        score_vendor_name = 15 if vendor_name_match_pass else 0
        score_category = 15 if category_match_pass else 0

        # Update shared state checks list with exact frontend keys
        state.checks_run["gst_registry_check"] = {
            "pass": gst_registered_pass and gst_active_pass,
            "score": score_gstin,
            "max_score": 30,
            "explanation": f"{gst_reg_explanation} {gst_active_explanation}".strip()
        }
        state.checks_run["vendor_name_match"] = {
            "pass": vendor_name_match_pass,
            "score": score_vendor_name,
            "max_score": 15,
            "explanation": vendor_name_explanation
        }
        state.checks_run["category_match"] = {
            "pass": category_match_pass,
            "score": score_category,
            "max_score": 15,
            "explanation": category_match_explanation
        }
        
        # Save temporary match reference on state for next agents
        state._gst_match = gst_match
        logger.info(f"[{self.name}] compliance checks completed. GST registration found: {gst_registered_pass}")

class PricingConsistencyAgent(Agent):
    """
    Consistency Agent evaluating price sanity checks against average cost limits.
    """
    def __init__(self):
        super().__init__(
            name="Pricing Consistency Agent",
            description="Evaluates if claim amounts fall within typical range limits for the vendor."
        )
        
    def execute(self, state: ClaimState) -> None:
        try:
            total_amount = float(state.extracted_data.get("total_amount", 0.0))
        except (ValueError, TypeError):
            total_amount = 0.0
            
        gst_match = getattr(state, "_gst_match", None)
        
        amount_range_pass = False
        min_range = 0
        max_range = 0
        if gst_match:
            price_range = gst_match.get("typical_price_range", {})
            min_range = price_range.get("min", 0)
            max_range = price_range.get("max", 0)
            amount_range_pass = total_amount <= max_range
            
        amount_range_explanation = f"Amount {total_amount} INR is within typical limits (max {max_range} INR) for this vendor." if amount_range_pass else (f"Claimed amount {total_amount} INR exceeds typical max limit ({max_range} INR) for this vendor category." if gst_match else "Amount consistency verification skipped (invalid GSTIN).")
        
        score_amount_range = 15 if amount_range_pass else 0

        state.checks_run["amount_range_check"] = {
            "pass": amount_range_pass,
            "score": score_amount_range,
            "max_score": 15,
            "explanation": amount_range_explanation
        }
        logger.info(f"[{self.name}] completed check. Price consistency pass: {amount_range_pass}")

class PersonnelEligibilityAgent(Agent):
    """
    Eligibility Agent evaluating employee profile parameters and corporate policy restrictions.
    """
    def __init__(self):
        super().__init__(
            name="Employee Eligibility Agent",
            description="Validates personnel profiles and spending limits in claims policies."
        )
        
    def execute(self, state: ClaimState) -> None:
        try:
            total_amount = float(state.extracted_data.get("total_amount", 0.0))
        except (ValueError, TypeError):
            total_amount = 0.0
            
        employees = ds.load_employees()
        policy = ds.load_policy_rules()
        
        employee_match = None
        for emp in employees:
            if emp.get("employee_id") == state.employee_id:
                employee_match = emp
                break
                
        employee_valid_pass = employee_match is not None
        employee_eligible_pass = employee_match is not None and state.claimed_category in employee_match.get("eligible_categories", [])
        
        # Verify limits
        employee_limit_pass = False
        if employee_match:
            emp_limit = employee_match.get("per_claim_limit", 0)
            policy_cat_limits = policy.get("category_limits", {})
            policy_cat_limit = policy_cat_limits.get(state.claimed_category, 0)
            employee_limit_pass = total_amount <= emp_limit and total_amount <= policy_cat_limit
            
        employee_valid_explanation = f"Valid employee ID: {employee_match.get('name')} ({employee_match.get('role')} - {employee_match.get('department')})." if employee_valid_pass else f"Employee ID '{state.employee_id}' not found in personnel directory."
        employee_eligible_explanation = f"Employee eligible to file claims under category '{state.claimed_category}'." if employee_eligible_pass else (f"Employee role/department is ineligible for '{state.claimed_category}' expenses." if employee_match else "Ineligibility (invalid employee ID).")
        
        if employee_match:
            emp_limit = employee_match.get("per_claim_limit", 0)
            policy_cat_limit = policy.get("category_limits", {}).get(state.claimed_category, 0)
            employee_limit_explanation = f"Amount is within employee claim limit ({emp_limit} INR) and category limit ({policy_cat_limit} INR)." if employee_limit_pass else (f"Amount exceeds employee limit ({emp_limit} INR) or category limit ({policy_cat_limit} INR)." if total_amount > emp_limit or total_amount > policy_cat_limit else "Limit check failed.")
        else:
            employee_limit_explanation = "Limit checks failed (invalid employee ID)."
            
        score_employee = 15 if (employee_valid_pass and employee_eligible_pass) else 0
        score_limit = 10 if employee_limit_pass else 0

        state.checks_run["employee_eligibility"] = {
            "pass": employee_valid_pass and employee_eligible_pass,
            "score": score_employee,
            "max_score": 15,
            "explanation": f"{employee_valid_explanation} {employee_eligible_explanation}".strip()
        }
        state.checks_run["spending_limit_check"] = {
            "pass": employee_limit_pass,
            "score": score_limit,
            "max_score": 10,
            "explanation": employee_limit_explanation
        }
        
        # Save temporary employee name reference on state
        state.employee_name = employee_match.get("name", "Unknown Employee") if employee_match else "Unknown Employee"
        state._policy = policy # Store policy reference for override thresholds
        logger.info(f"[{self.name}] checks completed. Profile valid: {employee_valid_pass}, Limits compliant: {employee_limit_pass}")

class ScoringEngineAgent(Agent):
    """
    Policy Routing Agent compiling risk metrics to route claim decisions.
    """
    def __init__(self):
        super().__init__(
            name="Scoring & Policy Engine Agent",
            description="Compiles total trust points and computes standard routing decisions."
        )
        
    def execute(self, state: ClaimState) -> None:
        # Sum up checks scores
        total_points = sum(check_val.get("score", 0) for check_val in state.checks_run.values())
        
        # Clamp score between 0 and 100
        total_points = max(0, min(100, total_points))
        state.trust_score = total_points
        
        # Determine recommendations based on threshold rules
        if total_points >= 80:
            state.ai_recommendation = "AUTO_APPROVED"
            state.status = "APPROVED"
        elif total_points >= 50:
            state.ai_recommendation = "REVIEW_NEEDED"
            state.status = "PENDING"
        else:
            state.ai_recommendation = "FLAGGED"
            state.status = "PENDING"
            
        # Check manual override trigger: if it exceeds manager approval thresholds in policy rules
        policy = getattr(state, "_policy", {})
        policy_thresholds = policy.get("manager_approval_thresholds", {})
        try:
            total_amount = float(state.extracted_data.get("total_amount", 0.0))
        except (ValueError, TypeError):
            total_amount = 0.0

        if state.ai_recommendation == "AUTO_APPROVED" and state.claimed_category in policy_thresholds:
            threshold = policy_thresholds.get(state.claimed_category)
            if total_amount > threshold:
                state.ai_recommendation = "REVIEW_NEEDED"
                state.status = "PENDING"
                logger.info(f"Escalated auto-approved claim to REVIEW_NEEDED since category '{state.claimed_category}' amount {total_amount} exceeds manager threshold of {threshold}.")

        logger.info(f"[{self.name}] Compiled score: {total_points}/100. AI Recommendation: {state.ai_recommendation}")

class ExecutiveReasoningAgent(Agent):
    """
    Co-Pilot reasoning agent generating clear natural explanations of findings.
    """
    def __init__(self):
        super().__init__(
            name="Executive Co-Pilot Reasoning Agent",
            description="Generates rich plain-language justifications of the auditor checks."
        )
        
    def execute(self, state: ClaimState) -> None:
        logger.info(f"[{self.name}] synthesizing plain text summary for score {state.trust_score}")
        
        claim_details = {
            "vendor_name": state.extracted_data.get("vendor_name"),
            "category": state.claimed_category,
            "total_amount": state.extracted_data.get("total_amount"),
            "bill_date": state.extracted_data.get("bill_date")
        }
        
        summary = gs.generate_plain_language_reasoning(
            claim_details=claim_details,
            checks_run=state.checks_run,
            score=state.trust_score,
            status=state.ai_recommendation,
            api_key=state.api_key
        )
        state.reasoning_trail = summary
        logger.info(f"[{self.name}] synthesized trail summary successfully.")

class AuditOrchestrator:
    """
    Coordinates and sequences the pipeline of audit agents.
    """
    def __init__(self):
        self.agents: List[Agent] = [
            BillExtractionAgent(),
            ProviderVerificationAgent(),
            PricingConsistencyAgent(),
            PersonnelEligibilityAgent(),
            ScoringEngineAgent(),
            ExecutiveReasoningAgent()
        ]
        
    def audit(self, state: ClaimState) -> ClaimState:
        logger.info("Initializing multi-agent audit run...")
        for agent in self.agents:
            agent.execute(state)
        logger.info("Multi-agent claim audit finished.")
        return state
