param(
    [string]$BaseUrl = "https://multi-agent-api-vkeu.onrender.com",
    [string]$Niche = "beginner home gardening",
    [string]$Platform = "Instagram Reels",
    [ValidateSet("auto", "en-US", "hi-IN", "bn-IN", "es-ES", "fr-FR", "pt-BR")]
    [string]$Language = "auto",
    [bool]$DryRun = $true,
    [switch]$StatusOnly
)

$secureToken = Read-Host -Prompt "API_ACCESS_TOKEN" -AsSecureString
$tokenPtr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureToken)

try {
    $apiToken = [Runtime.InteropServices.Marshal]::PtrToStringAuto($tokenPtr)
    $headers = @{ Authorization = "Bearer $apiToken" }

    if ($StatusOnly) {
        $status = Invoke-RestMethod -Method Get `
            -Uri "$BaseUrl/api/production-status" `
            -Headers $headers
        $status | ConvertTo-Json -Depth 10
        return
    }

    $keyPrefix = if ($DryRun) { "dry-run" } else { "live" }
    $payload = [ordered]@{
        niche           = $Niche
        platform        = $Platform
        dry_run         = $DryRun
        idempotency_key = "$keyPrefix-$([guid]::NewGuid().ToString('N'))"
    }
    if ($Language -ne "auto") {
        $payload["language"] = $Language
    }

    $start = Invoke-RestMethod -Method Post `
        -Uri "$BaseUrl/pipeline/auto-produce" `
        -Headers $headers `
        -ContentType "application/json" `
        -Body ($payload | ConvertTo-Json -Depth 10)

    $jobId = if ($start.job -and $start.job.job_id) { $start.job.job_id }
             elseif ($start.job_id) { $start.job_id }
             elseif ($start.id) { $start.id }
             else { $null }

    if ([string]::IsNullOrWhiteSpace($jobId)) {
        throw "No job_id returned: $($start | ConvertTo-Json -Depth 5)"
    }

    Write-Host "Submitted job_id=$jobId"

    $completed = $false
    for ($i = 0; $i -lt 96; $i++) {
        $job = $null
        for ($attempt = 1; $attempt -le 3; $attempt++) {
            try {
                $job = Invoke-RestMethod -Method Get `
                    -Uri "$BaseUrl/pipeline/auto-produce/$jobId" `
                    -Headers $headers `
                    -ErrorAction Stop
                break
            }
            catch {
                if ($attempt -eq 3) {
                    throw
                }
                Write-Warning "Poll request dropped (attempt $attempt/3); retrying shortly."
                Start-Sleep -Seconds $attempt
            }
        }

        if ($null -eq $job) {
            throw "Polling failed without a job response."
        }

        $state = if ($null -ne $job.status) { $job.status }
                 elseif ($job.job -and $null -ne $job.job.status) { $job.job.status }
                 else { $null }

        $stage = if ($null -ne $job.current_stage) { $job.current_stage }
                 elseif ($job.job -and $null -ne $job.job.current_stage) { $job.job.current_stage }
                 else { "unknown" }
        Write-Host "[$i] status=$state stage=$stage"

        if ($state -in @("completed", "failed", "hook_failed", "succeeded", "error")) {
            $job | ConvertTo-Json -Depth 10
            $completed = $true
            break
        }
        Start-Sleep -Seconds 5
    }
    if (-not $completed) {
        throw "Polling window expired after 8 minutes; job_id=$jobId may still be running. Query its status again."
    }
}
finally {
    if ($tokenPtr -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($tokenPtr)
    }
    $apiToken = $null
    $headers = $null
}
