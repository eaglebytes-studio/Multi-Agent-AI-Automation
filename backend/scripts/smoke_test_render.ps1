[CmdletBinding()]
param(
    [string]$BaseUrl = 'https://multi-agent-api-vkeu.onrender.com',
    [string]$Topic = '3 Free AI Tools for Solo Founders in 2026',
    [ValidateSet('Instagram Reels', 'YouTube Shorts', 'Facebook')]
    [string]$Platform = 'Instagram Reels',
    [string]$IdempotencyKey = '',
    [switch]$Fresh
)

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

if ($Fresh) {
    $suffix = [Guid]::NewGuid().ToString('N').Substring(0, 10)
    $Topic = "$Topic [smoke-$suffix]"
    if (-not [string]::IsNullOrWhiteSpace($IdempotencyKey)) {
        $IdempotencyKey = "$IdempotencyKey-$suffix"
    }
}
if ([string]::IsNullOrWhiteSpace($IdempotencyKey)) {
    $IdempotencyKey = "render-smoke-$([Guid]::NewGuid().ToString('N'))"
}

function Protect-Output([string]$Text, [string]$Token) {
    $secrets = @(
        $Token
        $env:API_ACCESS_TOKEN
        $env:GEMINI_API_KEY
        $env:GROQ_API_KEY
        $env:DATABASE_URL
        $env:ACTIVEPIECES_WEBHOOK_URL
        $env:N8N_WEBHOOK_URL
    ) | Where-Object { -not [string]::IsNullOrEmpty($_) } | Sort-Object Length -Descending -Unique

    foreach ($secret in $secrets) {
        $Text = $Text.Replace($secret, '[REDACTED]')
    }

    return $Text
}

function Invoke-BackendJson {
    param(
        [Parameter(Mandatory = $true)][string]$Method,
        [Parameter(Mandatory = $true)][string]$Uri,
        [Parameter(Mandatory = $true)][string]$Token,
        [string]$Body
    )

    $client = [System.Net.Http.HttpClient]::new()
    $request = [System.Net.Http.HttpRequestMessage]::new(
        [System.Net.Http.HttpMethod]::new($Method),
        $Uri
    )
    $response = $null
    $headerAdded = $request.Headers.TryAddWithoutValidation('Authorization', "Bearer $Token")
    if (-not $headerAdded) {
        $request.Dispose()
        $client.Dispose()
        throw 'Could not set the Authorization header.'
    }
    if ($PSBoundParameters.ContainsKey('Body')) {
        $request.Content = [System.Net.Http.StringContent]::new(
            $Body,
            [System.Text.Encoding]::UTF8,
            'application/json'
        )
    }

    try {
        $response = $client.SendAsync($request).GetAwaiter().GetResult()
        $responseText = $response.Content.ReadAsStringAsync().GetAwaiter().GetResult()
        $data = $null
        if (-not [string]::IsNullOrWhiteSpace($responseText)) {
            try {
                $data = $responseText | ConvertFrom-Json -ErrorAction Stop
            }
            catch {
                $data = $responseText
            }
        }
        return [pscustomobject]@{
            StatusCode = [int]$response.StatusCode
            Data = $data
            Raw = $responseText
        }
    }
    finally {
        if ($response) { $response.Dispose() }
        $request.Dispose()
        $client.Dispose()
    }
}

$BaseUrl = $BaseUrl.TrimEnd('/')
$contentUri = "$BaseUrl/api/content?limit=1"
$beforeResponse = Invoke-BackendJson -Method 'GET' -Uri $contentUri -Token $token
if ($beforeResponse.StatusCode -ne 200) {
    throw "Could not read the latest content item (HTTP $($beforeResponse.StatusCode)): $(Protect-Output $beforeResponse.Raw $token)"
}
$beforeItems = @($beforeResponse.Data)
$beforeContentId = 0
if ($beforeItems.Count -gt 0) {
    $beforeContentId = [int]$beforeItems[0].id
}

$requestBody = @{
    topic = $Topic
    platform = $Platform
    dry_run = $true
    auto_render = $false
    idempotency_key = $IdempotencyKey
} | ConvertTo-Json -Compress

$pipelineResponse = Invoke-BackendJson `
    -Method 'POST' `
    -Uri "$BaseUrl/pipeline/run" `
    -Token $token `
    -Body $requestBody
Write-Output "HTTP status: $($pipelineResponse.StatusCode)"
if ($pipelineResponse.StatusCode -ne 200) {
    throw "Pipeline request failed: $(Protect-Output $pipelineResponse.Raw $token)"
}
$run = $pipelineResponse.Data

$afterResponse = Invoke-BackendJson -Method 'GET' -Uri $contentUri -Token $token
if ($afterResponse.StatusCode -ne 200) {
    throw "Could not read generated content (HTTP $($afterResponse.StatusCode)): $(Protect-Output $afterResponse.Raw $token)"
}
$afterItems = @($afterResponse.Data)
$newItems = @($afterItems | Where-Object { [int]$_.id -gt $beforeContentId })
$contentItem = $null
if ($newItems.Count -gt 0) {
    $contentItem = $newItems | Sort-Object { [int]$_.id } -Descending | Select-Object -First 1
}
$scriptData = $null
if ($contentItem) {
    $scriptData = $contentItem.script_json
}

$hookCount = 0
$voiceoverCount = 0
$titleLength = 0
$hashtags = @()
$scenes = @()
if ($scriptData) {
    $wordPattern = "\b[\w]+(?:['’][\w]+)?\b"
    if ($scriptData.hook) {
        $hookCount = [regex]::Matches([string]$scriptData.hook, $wordPattern).Count
    }
    if ($scriptData.voiceover) {
        $voiceoverCount = [regex]::Matches([string]$scriptData.voiceover, $wordPattern).Count
    }
    if ($scriptData.title) {
        $titleLength = ([string]$scriptData.title).Length
    }
    $hashtags = @($scriptData.hashtags)
    $scenes = @($scriptData.scenes)
}

$visualsValid = $scenes.Count -gt 0
$captionsValid = $scenes.Count -gt 0
$aspectRatiosValid = $scenes.Count -gt 0
foreach ($scene in $scenes) {
    if ([string]$scene.visual -notmatch '\b9\s*:\s*16\b') {
        $visualsValid = $false
    }
    if ([string]::IsNullOrWhiteSpace([string]$scene.on_screen_caption)) {
        $captionsValid = $false
    }
    if ([string]$scene.aspect_ratio -ne '9:16') {
        $aspectRatiosValid = $false
    }
}

$checks = [ordered]@{
    'Fresh run (not deduplicated)' = ($run.deduplicated -eq $false)
    'Dry run enabled' = ($run.dry_run -eq $true)
    'Hook score at least 70' = ($null -ne $run.hook_score -and [int]$run.hook_score -ge 70)
    'No more than two retries' = ($null -ne $run.retries_used -and [int]$run.retries_used -le 2)
    'Media dispatch skipped as ready_for_media' = ($run.dispatch_status -eq 'ready_for_media')
    'No webhook dispatch' = ($run.webhook_dispatched -eq $false)
    'New content item saved' = ($null -ne $contentItem)
    'SEO title under 40 characters' = ($titleLength -gt 0 -and $titleLength -lt 40)
    'Caption is present' = (-not [string]::IsNullOrWhiteSpace([string]$scriptData.caption))
    'Hook is non-empty and at most 12 words' = ($hookCount -gt 0 -and $hookCount -le 12)
    'Hook duration is 3 seconds' = ($scriptData.hook_duration_seconds -eq 3)
    'Voiceover contains 80-110 words' = ($voiceoverCount -ge 80 -and $voiceoverCount -le 110)
    'Every scene has a 9:16 visual prompt' = $visualsValid
    'Every scene declares 9:16 aspect ratio' = $aspectRatiosValid
    'Every scene has an on-screen caption' = $captionsValid
    'Description and pinned comment are present' = (
        -not [string]::IsNullOrWhiteSpace([string]$scriptData.description) -and
        -not [string]::IsNullOrWhiteSpace([string]$scriptData.pinned_comment)
    )
    '#Shorts plus 3-5 additional hashtags' = (
        $hashtags.Count -ge 4 -and $hashtags.Count -le 6 -and $hashtags -contains '#Shorts'
    )
}

Write-Output "Run ID: $($run.run_id)"
Write-Output "Idempotency key: $IdempotencyKey"
Write-Output "Hook score: $($run.hook_score); retries: $($run.retries_used)"
Write-Output "Pipeline status: $($run.status); dispatch: $($run.dispatch_status)"
foreach ($check in $checks.GetEnumerator()) {
    $result = if ($check.Value) { 'PASS' } else { 'FAIL' }
    Write-Output "$result - $($check.Key)"
}

$failedChecks = @($checks.GetEnumerator() | Where-Object { -not $_.Value })
if ($failedChecks.Count -gt 0) {
    throw "Render smoke test failed $($failedChecks.Count) verification check(s)."
}

Write-Output 'Render smoke test passed. No media_url was supplied, so Activepieces dispatch was skipped.'
