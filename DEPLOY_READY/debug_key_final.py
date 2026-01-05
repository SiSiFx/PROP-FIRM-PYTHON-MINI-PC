import os
import requests
import json
import sys

def verify_and_ping():
    # The key provided by user
    raw_key = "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"
    key = raw_key.strip()
    
    print(f"DEBUG: Key length is {len(key)}")
    print(f"DEBUG: Key starts with: {key[:15]}")
    print(f"DEBUG: Key ends with: {key[-5:]}")
    
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://openrouter.ai",
        "X-Title": "QT Debugger"
    }
    
    data = {
        "model": "google/gemini-2.0-flash-exp:free",
        "messages": [{"role": "user", "content": "Ping"}]
    }
    
    print("\nAttempting secure ping to OpenRouter...")
    try:
        response = requests.post(url, headers=headers, json=data, timeout=15)
        print(f"STATUS: {response.status_code}")
        print(f"RESPONSE: {response.text}")
        
        if response.status_code == 200:
            print("\n✅ CONNECTION SUCCESSFUL!")
        elif response.status_code == 401:
            print("\n❌ 401 UNAUTHORIZED: Still getting 'User not found'.")
            print("This means the key itself is either REJECTED by OpenRouter or EXPIRED.")
        else:
            print(f"\n⚠️ UNEXPECTED STATUS: {response.status_code}")
            
    except Exception as e:
        print(f"❌ CRITICAL ERROR: {e}")

if __name__ == "__main__":
    verify_and_ping()
