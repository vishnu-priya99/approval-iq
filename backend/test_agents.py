import os
import sys

# Ensure backend directory is in the path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import agents
import mock_data_store as ds
import gemini_service as gs

def test_multi_agent_pipeline():
    print("==================================================")
    print("      TESTING OOP MULTI-AGENT AUDIT PIPELINE      ")
    print("==================================================")
    
    file_bytes = b"dummy file content"
    mime_type = "image/png"
    
    # Case 1: Auto-Approve (Sarah Jenkins, Hotel, Elite Stay Hotels, 5900 INR)
    # Expected Score: 100
    print("\n[AGENT TEST 1] Auditing Auto-Approve Claim...")
    state1 = agents.ClaimState(
        employee_id="EMP001",
        claimed_category="hotel",
        filename="receipt_auto_approve.png",
        file_bytes=file_bytes,
        mime_type=mime_type
    )
    
    orchestrator = agents.AuditOrchestrator()
    orchestrator.audit(state1)
    
    print(f"--> Extracted Vendor: {state1.extracted_data.get('vendor_name')}")
    print(f"--> Trust Score: {state1.trust_score}/100")
    print(f"--> AI Recommendation: {state1.ai_recommendation}")
    print(f"--> Outcome Status: {state1.status}")
    print(f"--> Reasoning Trail: {state1.reasoning_trail}")
    
    assert state1.trust_score == 100, f"Expected 100, got {state1.trust_score}"
    assert state1.ai_recommendation == "AUTO_APPROVED", f"Expected AUTO_APPROVED, got {state1.ai_recommendation}"
    assert state1.status == "APPROVED", f"Expected APPROVED, got {state1.status}"
    print("[OK] Agent Test 1 PASS")
    
    # Case 2: Review Needed (David Miller, Food, Gourmet Catering Services, 6000 INR)
    # Expected Score: 75
    print("\n[AGENT TEST 2] Auditing Review Needed Claim...")
    state2 = agents.ClaimState(
        employee_id="EMP002",
        claimed_category="food",
        filename="receipt_review.png",
        file_bytes=file_bytes,
        mime_type=mime_type
    )
    
    orchestrator.audit(state2)
    
    print(f"--> Extracted Vendor: {state2.extracted_data.get('vendor_name')}")
    print(f"--> Trust Score: {state2.trust_score}/100")
    print(f"--> AI Recommendation: {state2.ai_recommendation}")
    print(f"--> Outcome Status: {state2.status}")
    
    assert state2.trust_score == 75, f"Expected 75, got {state2.trust_score}"
    assert state2.ai_recommendation == "REVIEW_NEEDED", f"Expected REVIEW_NEEDED, got {state2.ai_recommendation}"
    print("[OK] Agent Test 2 PASS")
    
    # Case 3: Flagged (Alex Rivera, Travel, Shell Tech Solutions, 8500 INR)
    # Expected Score: 40
    print("\n[AGENT TEST 3] Auditing Flagged Claim...")
    state3 = agents.ClaimState(
        employee_id="EMP003",
        claimed_category="travel",
        filename="receipt_flagged.png",
        file_bytes=file_bytes,
        mime_type=mime_type
    )
    
    orchestrator.audit(state3)
    
    print(f"--> Extracted Vendor: {state3.extracted_data.get('vendor_name')}")
    print(f"--> Trust Score: {state3.trust_score}/100")
    print(f"--> AI Recommendation: {state3.ai_recommendation}")
    print(f"--> Outcome Status: {state3.status}")
    
    assert state3.trust_score == 40, f"Expected 40, got {state3.trust_score}"
    assert state3.ai_recommendation == "FLAGGED", f"Expected FLAGGED, got {state3.ai_recommendation}"
    print("[OK] Agent Test 3 PASS")
    
    print("\n==================================================")
    print("      ALL MULTI-AGENT UNIT TESTS PASSED!          ")
    print("==================================================")

if __name__ == "__main__":
    test_multi_agent_pipeline()
