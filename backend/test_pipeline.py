import os
import sys

# Ensure backend directory is in the path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import mock_data_store as ds
import gemini_service as gs

def run_local_pipeline_test():
    print("==================================================")
    print("          APPROVALIQ LOCAL PIPELINE TEST          ")
    print("==================================================")
    
    # 1. Test Case: Auto-Approve (Sarah Jenkins, Hotel, Elite Stay Hotels, 5000 INR)
    # Expected Score:
    # - GSTIN valid: +30
    # - Vendor name match: +15
    # - Category match: +15
    # - Typical range match: +15
    # - Employee valid/eligible: +15
    # - Spending limit match: +10
    # Total Expected: 100
    print("\n[TEST 1] Testing Auto-Approve Claim...")
    test_1_extraction = gs.get_mock_extraction("receipt_auto_approve.png", "hotel")
    print(f"Extracted GSTIN: {test_1_extraction['gstin']}")
    print(f"Extracted Vendor: {test_1_extraction['vendor_name']}")
    print(f"Extracted Amount: {test_1_extraction['total_amount']}")
    
    # Run the checks matching the main.py logic
    score, status = calculate_mock_score(
        employee_id="EMP001",
        claimed_category="hotel",
        amount=test_1_extraction["total_amount"],
        extracted_vendor=test_1_extraction["vendor_name"],
        extracted_gstin=test_1_extraction["gstin"]
    )
    print(f"--> Trust Score: {score}/100")
    print(f"--> Routing Decision: {status}")
    assert score == 100, f"Expected 100, got {score}"
    assert status == "AUTO_APPROVED", f"Expected AUTO_APPROVED, got {status}"
    print("[OK] Test 1 PASS")
    
    # 2. Test Case: Review Needed (David Miller, Food, Gourmet Catering Services, 6000 INR)
    # David's employee spending limit is 2000 INR. Claim amount is 6000 INR.
    # Expected Score:
    # - GSTIN valid: +30
    # - Vendor name match: +15
    # - Category match: +15
    # - Typical range match: +15 (range is 500-5000, wait, amount 6000 exceeds 5000 typical range max! So range match fails: +0)
    # - Employee valid/eligible: +15
    # - Spending limit match: +0 (6000 exceeds employee limit 2000 and category limit 3000)
    # Total Expected: 30 + 15 + 15 + 0 + 15 + 0 = 75
    # Total score 75 falls in range 50-79 -> REVIEW_NEEDED.
    print("\n[TEST 2] Testing Review Needed Claim...")
    test_2_extraction = gs.get_mock_extraction("receipt_review.png", "food")
    print(f"Extracted GSTIN: {test_2_extraction['gstin']}")
    print(f"Extracted Vendor: {test_2_extraction['vendor_name']}")
    print(f"Extracted Amount: {test_2_extraction['total_amount']}")
    
    score, status = calculate_mock_score(
        employee_id="EMP002",
        claimed_category="food",
        amount=test_2_extraction["total_amount"],
        extracted_vendor=test_2_extraction["vendor_name"],
        extracted_gstin=test_2_extraction["gstin"]
    )
    print(f"--> Trust Score: {score}/100")
    print(f"--> Routing Decision: {status}")
    assert score == 75, f"Expected 75, got {score}"
    assert status == "REVIEW_NEEDED", f"Expected REVIEW_NEEDED, got {status}"
    print("[OK] Test 2 PASS")

    # 3. Test Case: Flagged (Alex Rivera, Travel, Shell Tech Solutions, 8500 INR)
    # Vendor Shell Tech Solutions has suspended status in registry. Registered category is "office supplies" but claimed is "travel".
    # Expected Score:
    # - GSTIN valid: +0 (suspended)
    # - Vendor name match: +15 (Shell Tech Solutions matches)
    # - Category match: +0 (registered office supplies vs claimed travel)
    # - Typical range match: +0 (amount 8500 exceeds typical max 8000 for vendor)
    # - Employee valid/eligible: +15 (EMP003 is eligible for travel)
    # - Spending limit match: +10 (8500 is within employee limit 10000 and travel category limit 15000)
    # Total Expected: 0 + 15 + 0 + 0 + 15 + 10 = 40
    # Total score 40 is below 50 -> FLAGGED.
    print("\n[TEST 3] Testing Flagged / Reject Claim...")
    test_3_extraction = gs.get_mock_extraction("receipt_flagged.png", "travel")
    print(f"Extracted GSTIN: {test_3_extraction['gstin']}")
    print(f"Extracted Vendor: {test_3_extraction['vendor_name']}")
    print(f"Extracted Amount: {test_3_extraction['total_amount']}")
    
    score, status = calculate_mock_score(
        employee_id="EMP003",
        claimed_category="travel",
        amount=test_3_extraction["total_amount"],
        extracted_vendor=test_3_extraction["vendor_name"],
        extracted_gstin=test_3_extraction["gstin"]
    )
    print(f"--> Trust Score: {score}/100")
    print(f"--> Routing Decision: {status}")
    assert score == 40, f"Expected 40, got {score}"
    assert status == "FLAGGED", f"Expected FLAGGED, got {status}"
    print("[OK] Test 3 PASS")
    
    print("\n==================================================")
    print("        ALL LOCAL PIPELINE TESTS COMPLETED!        ")
    print("==================================================")

def calculate_mock_score(employee_id, claimed_category, amount, extracted_vendor, extracted_gstin):
    # Load registers
    gst_registry = ds.load_gst_registry()
    employees = ds.load_employees()
    policy = ds.load_policy_rules()
    
    # GST Match
    gst_match = None
    for entry in gst_registry:
        if entry["gstin"] == extracted_gstin:
            gst_match = entry
            break
            
    gst_reg_valid = gst_match is not None and gst_match["status"] == "valid"
    
    import difflib
    name_similarity = 0.0
    if gst_match:
        name_similarity = difflib.SequenceMatcher(None, gst_match["vendor_name"].lower(), extracted_vendor.lower()).ratio()
    vendor_name_match = gst_match is not None and name_similarity >= 0.6
    
    category_match = gst_match is not None and gst_match["registered_category"] == claimed_category
    
    amount_range_match = False
    if gst_match:
        amount_range_match = amount <= gst_match["typical_price_range"]["max"]
        
    # Employee Match
    emp_match = None
    for emp in employees:
        if emp["employee_id"] == employee_id:
            emp_match = emp
            break
            
    emp_valid_eligible = emp_match is not None and claimed_category in emp_match["eligible_categories"]
    
    limits_match = False
    if emp_match:
        limits_match = amount <= emp_match["per_claim_limit"] and amount <= policy["category_limits"].get(claimed_category, 0)
        
    # Calculate Score
    score_gst = 30 if gst_reg_valid else 0
    score_name = 15 if vendor_name_match else 0
    score_category = 15 if category_match else 0
    score_range = 15 if amount_range_match else 0
    score_emp = 15 if emp_valid_eligible else 0
    score_limits = 10 if limits_match else 0
    
    total_score = score_gst + score_name + score_category + score_range + score_emp + score_limits
    
    # Status Routing
    if total_score >= 80:
        status = "AUTO_APPROVED"
    elif total_score >= 50:
        status = "REVIEW_NEEDED"
    else:
        status = "FLAGGED"
        
    return total_score, status

if __name__ == "__main__":
    run_local_pipeline_test()
