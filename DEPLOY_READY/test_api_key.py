import os
import requests
import json

def test_openrouter():
    api_key = os.getenv('OPENROUTER_API_KEY', '').strip()
    
    if not api_key:
        print("❌ ERROR: OPENROUTER_API_KEY environment variable is empty!")
        return

    # Hide most of the key but show start/end for verification
    safe_key = f"{api_key[:6]}...{api_key[-4:]}" if len(api_key) > 10 else "TOO_SHORT"
    print(f"Testing key: {safe_key}")

    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    data = {
        "model": "google/gemini-2.0-flash-exp:free",
        "messages": [{"role": "user", "content": "Say hello"}]
    }

    print("Sending test request to OpenRouter...")
    try:
        response = requests.post(url, headers=headers, json=data, timeout=10)
        print(f"Status Code: {response.status_code}")
        print(f"Response Body: {response.text}")
        
        if response.status_code == 200:
            print("\n✅ SUCCESS! Your API key is working perfectly.")
        elif response.status_code == 401:
            print("\n❌ 401 UNAUTHORIZED: OpenRouter does not recognize this key.")
            print("Troubleshooting:")
            print("1. Did you copy the FULL key (starts with sk-or-v1-...)?")
            print("2. Is the key still active in your OpenRouter dashboard?")
            print("3. Check if you have a space or hidden character in the key.")
        else:
            print(f"\n⚠️ Unexpected Error: {response.status_code}")
            
    except Exception as e:
        print(f"❌ Connection Error: {e}")

if __name__ == "__main__":
    test_openrouter()
