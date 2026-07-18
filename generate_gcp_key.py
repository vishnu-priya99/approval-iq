import subprocess
import sys
import os

def main():
    try:
        print("1. Enabling GCP APIs (apikeys.googleapis.com & generativelanguage.googleapis.com)...")
        subprocess.run(
            ["gcloud", "services", "enable", "apikeys.googleapis.com", "generativelanguage.googleapis.com"], 
            check=True, 
            shell=True
        )
        
        print("\n2. Creating Gemini API Key in project...")
        subprocess.run(
            ["gcloud", "services", "api-keys", "create", "--display-name=Gemini API Key"], 
            check=True, 
            shell=True
        )
        
        print("\n3. Retrieving API Key metadata...")
        key_list_out = subprocess.check_output(
            ["gcloud", "services", "api-keys", "list", "--filter=displayName='Gemini API Key'", "--format=value(name)"],
            text=True,
            shell=True
        ).strip()
        
        if not key_list_out:
            raise ValueError("Could not find the created Gemini API Key in the project list.")
            
        key_name = key_list_out.splitlines()[0].strip()
        
        print("\n4. Extracting key value string...")
        key_val = subprocess.check_output(
            ["gcloud", "services", "api-keys", "get-key-string", key_name, "--format=value(keyString)"],
            text=True,
            shell=True
        ).strip()
        
        # Write to .env file in workspace root
        env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
        with open(env_path, "a", encoding="utf-8") as f:
            f.write(f"\nGEMINI_API_KEY={key_val}\n")
            
        print(f"\n[OK] Success! Gemini API Key created and saved to local file: {env_path}")
        
    except subprocess.CalledProcessError as e:
        print(f"\n[ERROR] CLI Command failed: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] Unexpected error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
