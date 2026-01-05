@echo off
title 🛠️ AI KEY FIXER
setlocal enabledelayedexpansion

set "KEY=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"

echo ============================================================
echo           🗝️  FORCING AI KEY REGISTRATION...
echo ============================================================
echo.

:: 1. Set for current session
set OPENROUTER_API_KEY=%KEY%
echo [1/3] Session key set.

:: 2. Set for user persistently (setx)
setx OPENROUTER_API_KEY "%KEY%" >nul 
echo [2/3] Persistent key (SETX) applied.

:: 3. Verification Test
echo [3/3] Running immediate connection test...
echo.

python -c "import os, requests; k='%KEY%'; r=requests.post('https://openrouter.ai/api/v1/chat/completions', headers={'Authorization': f'Bearer {k}', 'HTTP-Referer': 'https://openrouter.ai'}, json={'model': 'google/gemini-2.0-flash-exp:free', 'messages': [{'role': 'user', 'content': 'hi'}]}, timeout=10); print(f'STATUS: {r.status_code}'); print(f'REASON: {r.text}');"

echo.
echo ============================================================
echo ✅ FIX APPLIED! 
echo.
echo IMPORTANT: You MUST close this window AND your PowerShell
echo window and OPEN A NEW ONE for the changes to take effect.
echo ============================================================
pause
