# diagnostic_ai.ps1
$apiKey = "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"

Write-Host "--- AI CONNECTIVITY DIAGNOSTIC v2 (PowerShell) ---" -ForegroundColor Cyan

# 1. Force setting the environment variable in this process
$env:OPENROUTER_API_KEY = $apiKey
[Environment]::SetEnvironmentVariable("OPENROUTER_API_KEY", $apiKey, "User")

Write-Host "1. Testing with multiple Free Models..."
$models = @("google/gemini-2.0-flash-exp:free", "mistralai/mistral-7b-instruct:free", "meta-llama/llama-3.1-8b-instruct:free")

$uri = "https://openrouter.ai/api/v1/chat/completions"
$headers = @{
    "Authorization" = "Bearer $apiKey"
    "Content-Type"  = "application/json"
    "HTTP-Referer"  = "https://openrouter.ai"
    "X-Title"       = "QT Diagnostic"
}

foreach ($model in $models) {
    Write-Host "`n--- Testing Model: $model ---" -ForegroundColor Gray
    $body = @{
        model    = $model
        messages = @(@{ role = "user"; content = "Say Ping" })
    } | ConvertTo-Json

    try {
        $response = Invoke-RestMethod -Uri $uri -Method Post -Headers $headers -Body $body -ErrorAction Stop
        Write-Host "✅ SUCCESS! $model responded: $($response.choices[0].message.content)" -ForegroundColor Green
        break # Stop if one works
    } catch {
        $streamReader = New-Object System.IO.StreamReader($_.Exception.Response.GetResponseStream())
        $errorBody = $streamReader.ReadToEnd()
        $statusCode = $_.Exception.Response.StatusCode
        
        Write-Host "❌ FAILED ($statusCode)" -ForegroundColor Red
        Write-Host "Error Body: $errorBody"
        
        if ($errorBody -like "*User not found*" -or $statusCode -eq 401) {
            Write-Host "⚠️  AUTH ERROR: Your API key is rejected by OpenRouter." -ForegroundColor Yellow
            Write-Host "Check your account at https://openrouter.ai/keys"
        }
    }
}

Write-Host "`nDiagnostic Complete. Press any key to exit..."
$null = [Console]::ReadKey()
