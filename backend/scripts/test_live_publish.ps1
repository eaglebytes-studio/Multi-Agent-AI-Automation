[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("Instagram Reels", "YouTube Shorts", "Facebook")]
    [string]$Platform,

    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$Topic,

    [string]$IdempotencyKey,
    [string]$MediaUrl,
    [bool]$DryRun = $true,
    [switch]$AllowUnconfiguredWebhook,
    [string]$BaseUrl = "https://multi-agent-api-vkeu.onrender.com"
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($Topic)) {
    throw "Topic must not be empty."
}
if ($Topic.Trim().Length -gt 1000) {
    throw "Topic must be at most 1000 characters."
}

if ($DryRun) {
    if (-not [string]::IsNullOrWhiteSpace($MediaUrl)) {
        throw "Safe dry-run mode omits media_url so the backend cannot call Activepieces. Use -DryRun:`$false with an approved public HTTPS media URL only for an intentional live test."
    }
}
else {
    if ([string]::IsNullOrWhiteSpace($MediaUrl)) {
        throw "MediaUrl is required when -DryRun:`$false."
    }

    $mediaUri = $null
    if (-not [Uri]::TryCreate($MediaUrl.Trim(), [UriKind]::Absolute, [ref]$mediaUri) -or
        $mediaUri.Scheme -ne "https") {
        throw "MediaUrl must be an absolute public HTTPS URL when -DryRun:`$false."
    }
    $placeholderPattern = '(?i)(YOUR[-_]|ACTUAL[-_]PUBLIC|your-cloud|[<>]|(?:^|[./-])(?:example|invalid|test)(?:[./-]|$)|placeholder|replace[-_ ]?me|test-only|sample(?:[./_-]|\b))'
    if ($MediaUrl.Trim() -match $placeholderPattern) {
        throw "Provide a real, directly reachable HTTPS .mp4 URL without placeholder text or domains; no pipeline request was sent."
    }
    if ($mediaUri.AbsolutePath -notmatch '(?i)\.mp4$') {
        throw "MediaUrl must be a direct HTTPS .mp4 URL; no pipeline request was sent."
    }
}

if ([string]::IsNullOrWhiteSpace($IdempotencyKey)) {
    $IdempotencyKey = "live-test-$([Guid]::NewGuid().ToString('N'))"
}
elseif ($IdempotencyKey.Trim().Length -gt 255) {
    throw "IdempotencyKey must be at most 255 characters."
}
else {
    $IdempotencyKey = $IdempotencyKey.Trim()
}

if ([string]::IsNullOrWhiteSpace($BaseUrl)) {
    throw "BaseUrl must not be empty."
}
$BaseUrl = $BaseUrl.Trim().TrimEnd("/")
$baseUri = $null
if (-not [Uri]::TryCreate($BaseUrl, [UriKind]::Absolute, [ref]$baseUri) -or
    ($baseUri.Scheme -ne "https" -and $baseUri.Scheme -ne "http")) {
    throw "BaseUrl must be an absolute HTTP or HTTPS URL."
}
$requestUri = "$BaseUrl/pipeline/run"
$agentsUri = "$BaseUrl/api/agents"

$payload = [ordered]@{
    topic = $Topic.Trim()
    platform = $Platform
    dry_run = $DryRun
    idempotency_key = $IdempotencyKey
    auto_render = $false
}
if (-not $DryRun) {
    $payload.media_url = $MediaUrl.Trim()
}

$secureToken = $null
$tokenPointer = [IntPtr]::Zero
$token = $null
$headers = $null
$preflightInProgress = $false
try {
    $secureToken = Read-Host -Prompt "API_ACCESS_TOKEN (input is hidden)" -AsSecureString
    if ($secureToken.Length -eq 0) {
        throw "API_ACCESS_TOKEN must not be empty."
    }

    $tokenPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureToken)
    $token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($tokenPointer)
    $headers = @{ Authorization = "Bearer $token" }

    if (-not $DryRun) {
        $preflightInProgress = $true
        $agentConfig = Invoke-RestMethod `
            -Method Get `
            -Uri $agentsUri `
            -Headers $headers `
            -TimeoutSec 30
        $preflightInProgress = $false

        $webhookConfigured = ($null -ne $agentConfig) -and ($agentConfig.webhook_configured -eq $true)
        if ($null -ne $agentConfig -and $null -ne $agentConfig.platform_flags) {
            $platformFlags = ConvertTo-Json -InputObject $agentConfig.platform_flags -Compress -Depth 4
        }
        else {
            $platformFlags = "<missing>"
        }

        if (-not $webhookConfigured) {
            Write-Host "Preflight GET ${agentsUri}: webhook_configured=false; platform_flags=$platformFlags" -ForegroundColor Yellow
            if (-not $AllowUnconfiguredWebhook) {
                Write-Host "Live preflight blocked. No POST /pipeline/run was sent; no new run was created." -ForegroundColor Yellow
                return
            }
            Write-Warning "AllowUnconfiguredWebhook was set; continuing despite the failed webhook preflight."
        }
    }

    $body = ConvertTo-Json -InputObject $payload -Depth 10
    $response = Invoke-RestMethod `
        -Method Post `
        -Uri $requestUri `
        -Headers $headers `
        -ContentType "application/json" `
        -Body $body `
        -TimeoutSec 180
}
catch {
    if ($preflightInProgress) {
        throw "Webhook readiness preflight failed: $($_.Exception.Message)"
    }
    throw "Pipeline request failed: $($_.Exception.Message)"
}
finally {
    if ($tokenPointer -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($tokenPointer)
    }
    if ($secureToken) {
        $secureToken.Dispose()
    }
    $token = $null
    $headers = $null
}

[PSCustomObject]@{
    run_id = $response.run_id
    status = $response.status
    hook_score = $response.hook_score
    dispatch_status = $response.dispatch_status
    webhook_dispatched = $response.webhook_dispatched
    dispatch_reason = $response.dispatch_reason
} | Format-List
