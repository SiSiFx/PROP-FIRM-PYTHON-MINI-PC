# nuclear_fix_api.ps1
$VerifiedKey = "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"

Write-Host "☢️  NUCLEAR API FIX FOR POWERSHELL  ☢️" -ForegroundColor Red -BackgroundColor Black
Write-Host "This will clear all old keys and force the verified one." -ForegroundColor White

# 1. Clear current session variables
$env:OPENROUTER_API_KEY = $null
$env:OPENROUTER_API_KEY = $VerifiedKey
Write-Host "✅ Session variable reset." -ForegroundColor Green

# 2. Clear User and Machine level variables (where ghost keys hide)
[Environment]::SetEnvironmentVariable("OPENROUTER_API_KEY", $null, "User")
[Environment]::SetEnvironmentVariable("OPENROUTER_API_KEY", $null, "Machine")
[Environment]::SetEnvironmentVariable("OPENROUTER_API_KEY", $VerifiedKey, "User")
Write-Host "✅ System registry updated (User level)." -ForegroundColor Green

# 3. Final Verification Ping
Write-Host "`n📡 Testing connection with the forced key..." -ForegroundColor Cyan

$uri = "https://openrouter.ai/api/v1/chat/completions"
$headers = @{
    "Authorization" = "Bearer $VerifiedKey"
    "Content-Type"  = "application/json"
    "HTTP-Referer"  = "https://openrouter.ai"
    "X-Title"       = "QT Nuclear Fix"
}
$body = @{
    model    = "google/gemini-2.0-flash-exp:free"
    messages = @(@{ role = "user"; content = "Say FIX SUCCESSFUL" })
} | ConvertTo-Json

try {
    $response = Invoke-RestMethod -Uri $uri -Method Post -Headers $headers -Body $body -ErrorAction Stop
    $msg = $response.choices[0].message.content
    Write-Host "`n✨ SUCCESS! Response: $msg" -ForegroundColor Green
    Write-Host "`nYour remote PC is now ready. Please RESTART your PowerShell window now." -ForegroundColor Yellow
} catch {
    Write-Host "`n❌ FAILED AGAIN." -ForegroundColor Red
    $streamReader = New-Object System.IO.StreamReader($_.Exception.Response.GetResponseStream())
    $errorBody = $streamReader.ReadToEnd()
    Write-Host "Error: $errorBody"
}

Write-Host "`nDone. Press Enter to exit..."
$null = [Console]::ReadLine()
