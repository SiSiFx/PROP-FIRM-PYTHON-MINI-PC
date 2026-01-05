# AI PowerShell Setup
$key = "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"

Write-Host "🚀 Setting OpenRouter API Key for PowerShell..." -ForegroundColor Cyan

# Set for current session
$env:OPENROUTER_API_KEY = $key

# Set persistently for the user
[Environment]::SetEnvironmentVariable("OPENROUTER_API_KEY", $key, "User")

Write-Host "✅ API Key configured!" -ForegroundColor Green
Write-Host "⚠️  Please restart your terminal to ensure all processes see the change." -ForegroundColor Yellow
Write-Host "You can now run .\run_master.bat" -ForegroundColor White
