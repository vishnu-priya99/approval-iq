import os
import json
from typing import List, Dict, Any

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
GST_REGISTRY_PATH = os.path.join(BASE_DIR, "mock_gst_registry.json")
EMPLOYEES_PATH = os.path.join(BASE_DIR, "mock_employees.json")
POLICY_RULES_PATH = os.path.join(BASE_DIR, "mock_policy_rules.json")
CLAIMS_PATH = os.path.join(BASE_DIR, "claims.json")

def _load_json_file(file_path: str, default_val: Any) -> Any:
    if not os.path.exists(file_path):
        _save_json_file(file_path, default_val)
        return default_val
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default_val

def _save_json_file(file_path: str, data: Any):
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

def load_gst_registry() -> List[Dict[str, Any]]:
    return _load_json_file(GST_REGISTRY_PATH, [])

def save_gst_registry(data: List[Dict[str, Any]]):
    _save_json_file(GST_REGISTRY_PATH, data)

def load_employees() -> List[Dict[str, Any]]:
    return _load_json_file(EMPLOYEES_PATH, [])

def save_employees(data: List[Dict[str, Any]]):
    _save_json_file(EMPLOYEES_PATH, data)

def load_policy_rules() -> Dict[str, Any]:
    return _load_json_file(POLICY_RULES_PATH, {})

def save_policy_rules(data: Dict[str, Any]):
    _save_json_file(POLICY_RULES_PATH, data)

def load_claims() -> List[Dict[str, Any]]:
    return _load_json_file(CLAIMS_PATH, [])

def save_claims(claims: List[Dict[str, Any]]):
    _save_json_file(CLAIMS_PATH, claims)

def add_or_update_claim(claim: Dict[str, Any]) -> List[Dict[str, Any]]:
    claims = load_claims()
    for idx, c in enumerate(claims):
        if c.get("id") == claim.get("id"):
            claims[idx] = claim
            break
    else:
        claims.append(claim)
    save_claims(claims)
    return claims

def reset_claims():
    save_claims([])
