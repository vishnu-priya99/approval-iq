import os
import json
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger("approval_iq.gemini")

# Try importing google-generativeai
try:
    import google.generativeai as genai
    HAS_GENAI = True
except ImportError:
    HAS_GENAI = False

def get_genai_client(api_key: Optional[str] = None):
    if not HAS_GENAI:
        raise ImportError("google-generativeai package is not installed. Run 'pip install google-generativeai'.")
    
    key = api_key or os.getenv("GEMINI_API_KEY")
    if not key:
        return None
    
    genai.configure(api_key=key)
    return genai

def extract_receipt_details(image_bytes: bytes, mime_type: str, api_key: Optional[str] = None, filename: str = "", claimed_category: str = "") -> Dict[str, Any]:
    """
    Extracts structured billing details from receipt images using Gemini Vision.
    If API key is missing, triggers mock fallback based on file naming or category.
    """
    genai_client = get_genai_client(api_key)
    
    if not genai_client:
        logger.warning("No Gemini API key found. Triggering mock extraction fallback.")
        return get_mock_extraction(filename, claimed_category)
    
    try:
        model = genai_client.GenerativeModel('gemini-1.5-flash')
        image_part = {
            "mime_type": mime_type,
            "data": image_bytes
        }
        
        prompt = """
        You are an expert expense claim processing OCR agent.
        Analyze the uploaded invoice/receipt image and extract the following details as a valid JSON object.
        Do not include any markdown formatting, backticks (like ```json), or explanation outside the JSON. Return ONLY the raw JSON string.

        JSON Structure:
        {
          "gstin": "string or null",  // Extract the 15-character GSTIN (typically starts with state code e.g. '27' in Maharashtra, India). If not found, return null.
          "vendor_name": "string",    // Name of the business/merchant/vendor.
          "bill_date": "string",      // Date of the bill in YYYY-MM-DD format (or as printed if format cannot be resolved).
          "total_amount": number,     // Total bill amount as a float/number.
          "category": "string",       // Infer the category. Must be one of: "travel", "hotel", "food", "office supplies".
          "line_items": [
            {
              "description": "string",
              "amount": number
            }
          ],
          "taxes": {
            "cgst": number,           // 0 if not present
            "sgst": number,           // 0 if not present
            "igst": number            // 0 if not present
          }
        }
        """
        
        response = model.generate_content(
            contents=[image_part, prompt],
            generation_config={"response_mime_type": "application/json"}
        )
        
        text = response.text.strip()
        # Fallback text cleaning in case JSON mode failed to strip backticks
        if text.startswith("```"):
            lines = text.splitlines()
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines[-1].strip() == "```":
                lines = lines[:-1]
            text = "\n".join(lines).strip()
            
        data = json.loads(text)
        return data
        
    except Exception as e:
        logger.error(f"Gemini API error during extraction: {e}. Falling back to mock extraction.")
        return get_mock_extraction(filename, claimed_category, error_msg=str(e))

def generate_plain_language_reasoning(claim_details: Dict[str, Any], checks_run: Dict[str, Any], score: int, status: str, api_key: Optional[str] = None) -> str:
    """
    Generates a natural plain-language summary of the claim evaluation and scoring logic.
    """
    genai_client = get_genai_client(api_key)
    
    if not genai_client:
        return get_mock_reasoning(claim_details, checks_run, score, status)
        
    try:
        model = genai_client.GenerativeModel('gemini-1.5-flash')
        
        prompt = f"""
        You are an Intelligent Expense Claim Auditor.
        Review the following expense claim details and the automated verification checks.
        Write a concise, professional, yet friendly executive summary of the audit findings.
        Explain in plain language why the claim received a score of {score}/100 and the resulting status of {status}.
        
        Claim Details:
        - Vendor: {claim_details.get('vendor_name')}
        - Claimed Category: {claim_details.get('category')}
        - Total Amount: {claim_details.get('total_amount')} INR
        - Date: {claim_details.get('bill_date')}
        
        Automated Check Results:
        {json.dumps(checks_run, indent=2)}
        
        Rules of writing:
        - Keep it under 4 sentences.
        - Highlight specific failure reasons if the score was penalized.
        - Be clear and authoritative yet helpful.
        - Do not use markdown headers or lists, just return a single cohesive paragraph.
        """
        
        response = model.generate_content(prompt)
        return response.text.strip()
        
    except Exception as e:
        logger.error(f"Gemini API error during reasoning: {e}. Falling back to mock reasoning.")
        return get_mock_reasoning(claim_details, checks_run, score, status)

def get_mock_extraction(filename: str, claimed_category: str, error_msg: str = "") -> Dict[str, Any]:
    """
    Provides rich mock extraction schemas for seamless demonstration when Gemini API is offline/unconfigured.
    """
    fn = filename.lower()
    cat = claimed_category.lower() if claimed_category else ""
    
    # Case 1: Auto-Approve (Elite Stay Hotels)
    if "auto_approve" in fn or "approve" in fn or cat == "hotel":
        return {
            "gstin": "27AAAAA1111A1Z1",
            "vendor_name": "Elite Stay Hotels",
            "bill_date": "2026-07-15",
            "total_amount": 5900.0,
            "category": "hotel",
            "line_items": [
                {"description": "Standard Room Rent (2 Nights)", "amount": 5000.0}
            ],
            "taxes": {
                "cgst": 450.0,
                "sgst": 450.0,
                "igst": 0.0
            },
            "_mock_active": True,
            "_api_error": error_msg
        }
        
    # Case 2: Category Mismatch / Exceeded limits (Gourmet Catering Services)
    elif "review" in fn or cat == "food":
        return {
            "gstin": "27FOODD2222F2Z2",
            "vendor_name": "Gourmet Catering Services",
            "bill_date": "2026-07-16",
            "total_amount": 6000.0,
            "category": "food",
            "line_items": [
                {"description": "Catering Service (Staff Event)", "amount": 6000.0}
            ],
            "taxes": {
                "cgst": 0.0,
                "sgst": 0.0,
                "igst": 0.0
            },
            "_mock_active": True,
            "_api_error": error_msg
        }
        
    # Case 3: Suspended GSTIN / Wrong Category / Exceeded Range (Shell Tech Solutions)
    elif "flagged" in fn or "reject" in fn or cat == "office supplies":
        return {
            "gstin": "27SUSPEND1111S1",
            "vendor_name": "Shell Tech Solutions",
            "bill_date": "2026-07-17",
            "total_amount": 8500.0,
            "category": "office supplies",
            "line_items": [
                {"description": "Premium Ergonomic Keyboard & Mouse Set", "amount": 8500.0}
            ],
            "taxes": {
                "cgst": 0.0,
                "sgst": 0.0,
                "igst": 0.0
            },
            "_mock_active": True,
            "_api_error": error_msg
        }
        
    # Default case (random generated look)
    return {
        "gstin": "27AAAAA1111A1Z1",
        "vendor_name": "Generic Office Supplies",
        "bill_date": "2026-07-18",
        "total_amount": 1200.0,
        "category": "office supplies",
        "line_items": [
            {"description": "Printer Paper Reams", "amount": 1200.0}
        ],
        "taxes": {
            "cgst": 108.0,
            "sgst": 108.0,
            "igst": 0.0
        },
        "_mock_active": True,
        "_api_error": error_msg
    }

def get_mock_reasoning(claim_details: Dict[str, Any], checks_run: Dict[str, Any], score: int, status: str) -> str:
    """
    Simulates reasoning output locally.
    """
    vendor = claim_details.get("vendor_name", "Vendor")
    category = claim_details.get("category", "expense")
    amount = claim_details.get("total_amount", 0.0)
    
    reasons = []
    for check_name, check_data in checks_run.items():
        if not check_data.get("pass", False):
            reasons.append(check_data.get("explanation", f"Failed {check_name}."))
            
    reasons_str = " ".join(reasons)
    
    if status == "AUTO_APPROVED":
        return f"This claim for {amount} INR at {vendor} has been auto-approved. All verification checks passed, including a valid GSTIN registry record, pricing consistency, and employee policy allowance. No human review is required."
    elif status == "REVIEW_NEEDED":
        return f"The claim for {amount} INR at {vendor} requires human review (Score: {score}/100). Evaluation identified minor policy discrepancies: {reasons_str or 'The claim is flagged for secondary validation by policy guidelines.'}"
    else:
        return f"CRITICAL: The claim has been flagged for rejection (Score: {score}/100) due to high-risk issues: {reasons_str or 'Multiple verification checks failed, including unregistered/suspended vendor status and limit violations.'}"
