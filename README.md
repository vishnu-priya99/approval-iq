# ApprovalIQ — Intelligent Enterprise Expense Co-pilot

🚀 **Live Deployed Application**: **[https://approval-iq-256278083968.us-central1.run.app](https://approval-iq-256278083968.us-central1.run.app)**  
☁️ **Hosted on**: Google Cloud Run

ApprovalIQ is an Intelligent Enterprise Co-pilot for expense claim approvals built for a hackathon demo. It verifies invoices against a mock GST registry, validates employee eligibility, computes a trust score, and routes high-scoring claims to auto-approval while placing lower-scoring claims in a human review gate.

---

## ⚠️ The Problem

Corporate expense auditing is traditionally slow, manual, and highly error-prone. Compliance teams must manually check merchant tax registrations, verify invoice data matches corporate policy guidelines, and ensure claims don't violate role spending limits. This administrative lag causes delayed employee reimbursements, opens doors for compliance leaks, and consumes massive enterprise hours.

## 💡 The Solution

ApprovalIQ introduces an autonomous **multi-agent pipeline** powered by **Google Gemini 1.5 Flash**. 
By uploading a receipt image, the pipeline instantly extracts text details and coordinates specialized agents to check active GST records, score price bands, and verify employee spending rules. High-scoring claims are automatically approved in seconds, while high-risk transactions are flagged with intuitive red warning alerts for quick manual gate decisions.

---

## 🛠️ Tech Stack

- **AI Core**: Google Gemini 1.5 Flash (vision document extraction & reasoning trail generation)
- **Backend**: FastAPI (ASGI Python API), Pydantic (data validation)
- **Frontend**: React, Tailwind CSS, SVG Interactive gauges & Built-in HTML5 Web Recorder
- **Deployment**: Google Cloud Run (Docker-based containerized hosting)
- **DevOps/Local**: Python wrapper orchestration (`run.py`)

---

## ⚡ Quick Start (Local Run)

Start the entire application (FastAPI backend + React frontend + auto-browser open) with a single command:

```powershell
python run.py
```
This script will automatically:
1. Verify and install python dependencies from `requirements.txt`.
2. Generate the three sample test receipts inside the `test_receipts/` directory.
3. Start the FastAPI server on [http://localhost:8000](http://localhost:8000).
4. Launch your browser window directly to the application.

---

## 🎯 2-Minute Demo Script

ApprovalIQ is pre-populated with data configured to demo the three core claim outcomes. Use the pre-generated receipt images in the `test_receipts/` folder when following this flow:

### 1. The Auto-Approved Path (Score: 100/100)
- **Employee Profile**: Select **Sarah Jenkins** (Manager, ID: `EMP001`).
- **Category**: Select **Hotel Stay**.
- **Receipt File**: Upload `test_receipts/receipt_auto_approve.png`.
- **Action**: Click **Trigger Audit Engine**.
- **Outcome**: The live step-by-step panel will show the audit trail executing. Since the GSTIN is valid, the vendor matches the registry, pricing fits standard limits, and the employee is eligible, the claim scores **100/100** and is **AUTO-APPROVED** (skipping the review gate but logging the audit trails).

### 2. The Review Needed Path (Score: 75/100)
- **Employee Profile**: Select **David Miller** (Associate, ID: `EMP002`, claim limit is 2,000 INR).
- **Category**: Select **Food & Catering**.
- **Receipt File**: Upload `test_receipts/receipt_review.png` (amount is 6,000 INR).
- **Action**: Click **Trigger Audit Engine**.
- **Outcome**: The engine flags that the claim amount (6,000 INR) exceeds the employee's per-claim policy limit (2,000 INR) and also exceeds the typical price range (500-5000 INR) registered for the caterer. The claim scores **75/100** and routes to **REVIEW NEEDED**.
- **Gate Audit**: Click the **Approver Gate** tab in the header. Select `CLMXXXX` from the queue, review the side-by-side receipt OCR and the score breakdown, enter audit comments, and click **Approve** or **Reject**.

### 3. The Flagged / High-Risk Path (Score: 40/100)
- **Employee Profile**: Select **Alex Rivera** (Senior Engineer, ID: `EMP003`).
- **Category**: Select **Travel & Transport**.
- **Receipt File**: Upload `test_receipts/receipt_flagged.png`.
- **Action**: Click **Trigger Audit Engine**.
- **Outcome**: The registry lookup flags that the vendor's GSTIN (`27SUSPEND1111S1`) has been **SUSPENDED**. The vendor's registered category (office supplies) also mismatches the claimed category (travel). The claim scores a failing **40/100** and routes to **FLAGGED** (shown in warning red styling in the queue).

### 4. Interactive Simulation (Policy Engine)
- Go to the **Policy Engine** tab in the header.
- Judges can adjust the mock JSON registry files, personnel spending limits, or category thresholds in real-time and re-run the uploads to show dynamic scoring response.

---

## 🚀 One-Command Cloud Deploy (Google Cloud Run)

ApprovalIQ is package-ready with a `Dockerfile` and configured to serve both backend and frontend as a unified container service. You can deploy it to Google Cloud Run with a single terminal command:

```bash
gcloud run deploy approval-iq --source . --region us-central1 --allow-unauthenticated
```
*GCP will compile the build, deploy the FastAPI container, and output a live public URL for judges.*

---

## 🔑 Gemini API Configuration

To enable real-time receipt vision OCR, configure the API Key:
1. **In local shell**: Execute this command in your PowerShell terminal to securely write it to a local `.env` file without echoing the key:
   ```powershell
   $val = [System.Net.NetworkCredential]::new("", (Read-Host -AsSecureString "Enter GEMINI_API_KEY")).Password; Add-Content -Path .env -Value "GEMINI_API_KEY=$val"; Write-Host "Saved."
   ```
2. **In the Web UI**: Click the **Settings Gear** in the top-right header and paste your key. If set, the React client automatically attaches the key to the request headers, bypassing environment setup entirely!
