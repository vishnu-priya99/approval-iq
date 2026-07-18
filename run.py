import os
import sys
import subprocess
import time
import webbrowser

def check_and_install_dependencies():
    print("Checking dependencies...")
    try:
        import fastapi
        import uvicorn
        import google.generativeai
        import PIL
        print("All dependencies already installed.")
    except ImportError:
        print("Some dependencies are missing. Installing from requirements.txt...")
        # Check if uv is available
        has_uv = False
        try:
            subprocess.run(["uv", "--version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            has_uv = True
        except FileNotFoundError:
            pass
            
        if has_uv:
            print("Using fast 'uv' package installer...")
            subprocess.check_call(["uv", "pip", "install", "-r", "requirements.txt"])
        else:
            print("Using standard 'pip' package installer...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])

def ensure_receipts_generated():
    test_receipts_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_receipts")
    receipt_files = ["receipt_auto_approve.png", "receipt_review.png", "receipt_flagged.png"]
    all_exist = all(os.path.exists(os.path.join(test_receipts_dir, f)) for f in receipt_files)
    
    if not all_exist:
        print("Test receipts are missing. Running generator...")
        subprocess.check_call([sys.executable, "generate_test_receipts.py"])
    else:
        print("Demo receipts verified in test_receipts/ folder.")

def start_server():
    print("\n--------------------------------------------------")
    print("             STARTING APPROVALIQ SERVER             ")
    print("--------------------------------------------------")
    print("Server will start on http://localhost:8000")
    print("Open the app in your browser and upload the test bills!")
    print("Press Ctrl+C to stop.")
    print("--------------------------------------------------\n")
    
    # Auto open browser after a short delay
    def open_browser():
        time.sleep(1.5)
        print("Opening browser...")
        webbrowser.open("http://localhost:8000/")
        
    import threading
    threading.Thread(target=open_browser, daemon=True).start()
    
    # Run uvicorn server
    # We run as module to ensure proper python path imports
    subprocess.run([sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000"])

if __name__ == "__main__":
    check_and_install_dependencies()
    ensure_receipts_generated()
    start_server()
