$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Net.Http

$token = $env:API_ACCESS_TOKEN
if ([string]::IsNullOrWhiteSpace($token)) {
    $secureToken = Read-Host -Prompt 'API_ACCESS_TOKEN' -AsSecureString
    $tokenPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureToken)
    try {
        $token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($tokenPointer)
    }
    finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($tokenPointer)
    }
}

$token = $token.Trim()
if ([string]::IsNullOrWhiteSpace($token)) {
    throw 'A non-empty API_ACCESS_TOKEN is required.'
}

Write-Output "Token length: $($token.Length)"

function Protect-Output([string]$Text, [string]$Token) {
    $secrets = @(
        $Token
        $env:API_ACCESS_TOKEN
        $env:GEMINI_API_KEY
        $env:GROQ_API_KEY
        $env:DATABASE_URL
    ) | Where-Object { -not [string]::IsNullOrEmpty($_) } | Sort-Object Length -Descending -Unique

    foreach ($secret in $secrets) {
        $Text = $Text.Replace($secret, '[REDACTED]')
    }

    return $Text
}

$uri = 'https://multi-agent-api-vkeu.onrender.com/pipeline/run'
$body = @{
    topic = '3 Free AI Tools for Solo Founders in 2026'
    platform = 'Instagram Reels'
    dry_run = $true
    idempotency_key = 'render-smoke-ig-001'
} | ConvertTo-Json -Compress

$client = [System.Net.Http.HttpClient]::new()
$request = [System.Net.Http.HttpRequestMessage]::new([System.Net.Http.HttpMethod]::Post, $uri)
$request.Content = [System.Net.Http.StringContent]::new($body, [System.Text.Encoding]::UTF8, 'application/json')
$headerAdded = $request.Headers.TryAddWithoutValidation('Authorization', "Bearer $token")
if (-not $headerAdded) {
    $request.Dispose()
    $client.Dispose()
    throw 'Could not set the Authorization header.'
}

try {
    $response = $client.SendAsync($request).GetAwaiter().GetResult()
    $statusCode = [int]$response.StatusCode
    $responseBody = $response.Content.ReadAsStringAsync().GetAwaiter().GetResult()
    Write-Output "HTTP status: $statusCode"

    if ($statusCode -eq 200) {
        try {
            $parsed = $responseBody | ConvertFrom-Json -ErrorAction Stop
            $output = ConvertTo-Json -InputObject $parsed -Depth 100
        }
        catch {
            $output = $responseBody
        }
    }
    else {
        $output = $responseBody
    }

    Write-Output (Protect-Output -Text $output -Token $token)
}
catch {
    Write-Output "Request failed before receiving an HTTP response ($($_.Exception.GetType().Name))."
    exit 1
}
finally {
    if ($response) { $response.Dispose() }
    $request.Dispose()
    $client.Dispose()
}
