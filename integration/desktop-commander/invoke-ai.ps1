param(
    [Parameter(Mandatory=$true)][string]$WorkspaceRoot,
    [Parameter(Mandatory=$true)][string]$ApprovedCommit,
    [int]$ProviderTimeoutSeconds = 45
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$utf8 = New-Object System.Text.UTF8Encoding($false)
$OutputEncoding = $utf8
[Console]::OutputEncoding = $utf8

$inputStream = [Console]::OpenStandardInput()
$memory = New-Object System.IO.MemoryStream
$inputStream.CopyTo($memory)
try {
    $strictUtf8 = New-Object System.Text.UTF8Encoding($false, $true)
    $question = $strictUtf8.GetString($memory.ToArray())
} catch {
    [Console]::Out.WriteLine('{"ok":false,"error":{"code":"INVALID_UTF8","message":"question must be valid UTF-8"}}')
    exit 1
}
if (-not $question.Trim()) {
    [Console]::Out.WriteLine('{"ok":false,"error":{"code":"EMPTY_AI_QUERY","message":"question is required"}}')
    exit 1
}
if ($question.Length -gt 12000) {
    [Console]::Out.WriteLine('{"ok":false,"error":{"code":"AI_QUERY_TOO_LARGE","message":"question exceeds 12000 characters; register or summarize large documents separately"}}')
    exit 1
}

$prompt = @"
You are executing the user's local Iran Legal Agent in STRICT READ-ONLY mode.
Workspace: $WorkspaceRoot
Approved local-agent commit: $ApprovedCommit
Use the workspace Iran Legal System Director Skill and delegate substantive Iranian-law analysis to the iran-legal-agent subagent when supported.
Read and obey iran-legal-project-instructions-v2.0.0-rc2.md, runtime/current-source-manifest.json, routed project-sources, and local Agent instructions. Verify baseline identity before relying on Sources.
"@
$prompt += @"
Do not edit files, create commits, install packages, send/file/pay/sign/contact, enable adapters, or invent law/facts/citations. External web verification is allowed only when the user's question explicitly asks for current web verification and your harness actually supports it; otherwise preserve NOT_ASSESSED/currentness limits.
Return the user-facing answer in Persian. Do not expose chain-of-thought. Provide concise evidence-backed reasoning, strongest counter-position, one blocker, next safe step, currentness status, and Human/Live limitations.

USER QUESTION:
$question
"@

$attempts = New-Object System.Collections.Generic.List[object]
function Clean-Message([string]$Text) {
    if (-not $Text) { return '' }
    $clean = [regex]::Replace($Text, "`e\[[0-9;?]*[ -/]*[@-~]", '')
    if ($clean.Length -gt 3000) { return $clean.Substring($clean.Length - 3000) }
    return $clean
}
function Record-Failure([string]$Provider, [int]$ExitCode, [string]$Message, [bool]$TimedOut=$false) {
    $attempts.Add([ordered]@{
        provider=$Provider; exit_code=$ExitCode; timed_out=$TimedOut; message=(Clean-Message $Message)
    }) | Out-Null
}
function Success([string]$Provider, [string]$Output) {
    $payload = [ordered]@{
        ok=$true; provider=$Provider; approved_commit=$ApprovedCommit; read_only=$true
        output=$Output.Trim(); failed_providers=$attempts.ToArray()
    }
    [Console]::Out.WriteLine(($payload | ConvertTo-Json -Depth 12 -Compress))
    exit 0
}
function Invoke-IsolatedPowerShell([string]$Provider, [string]$ProviderExe, [string]$ScriptText) {
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($ScriptText))
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
    $psi.Arguments = "-NoProfile -ExecutionPolicy Bypass -EncodedCommand $encoded"
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.CreateNoWindow = $true
    $psi.WorkingDirectory = $WorkspaceRoot
    $psi.EnvironmentVariables['IRAN_LEGAL_AI_PROMPT'] = $prompt
    $psi.EnvironmentVariables['IRAN_LEGAL_WORKSPACE'] = $WorkspaceRoot
    $psi.EnvironmentVariables['IRAN_LEGAL_PROVIDER_EXE'] = $ProviderExe
    $proc = New-Object System.Diagnostics.Process
    $proc.StartInfo = $psi
    if (-not $proc.Start()) { return [pscustomobject]@{exit_code=1;stdout='';stderr='start failed';timed_out=$false} }
    $outTask = $proc.StandardOutput.ReadToEndAsync()
    $errTask = $proc.StandardError.ReadToEndAsync()
    $done = $proc.WaitForExit([Math]::Max(1,$ProviderTimeoutSeconds) * 1000)
    if (-not $done) {
        & "$env:SystemRoot\System32\taskkill.exe" /PID $proc.Id /T /F 2>$null | Out-Null
        try { $proc.WaitForExit() } catch {}
    }
    $stdout = $outTask.Result
    $stderr = $errTask.Result
    return [pscustomobject]@{
        exit_code=($(if($done){$proc.ExitCode}else{124})); stdout=$stdout; stderr=$stderr; timed_out=(-not $done)
    }
}
function Try-Provider([string]$Name, [string]$Exe, [string]$ScriptText) {
    if (-not $Exe) { Record-Failure $Name 127 'command unavailable'; return }
    try {
        $r = Invoke-IsolatedPowerShell $Name $Exe $ScriptText
        $combined = (($r.stdout + "`n" + $r.stderr).Trim())
        if ($r.exit_code -eq 0 -and $r.stdout.Trim()) { Success $Name $r.stdout }
        Record-Failure $Name $r.exit_code $combined $r.timed_out
    } catch { Record-Failure $Name 1 $_.Exception.Message }
}

$cursor = (Get-Command cursor-agent.cmd -ErrorAction SilentlyContinue).Source
Try-Provider 'cursor-agent' $cursor @'
& $env:IRAN_LEGAL_PROVIDER_EXE --print --output-format text --mode ask --trust --workspace $env:IRAN_LEGAL_WORKSPACE $env:IRAN_LEGAL_AI_PROMPT
exit $LASTEXITCODE
'@

$codex = (Get-Command codex.exe -ErrorAction SilentlyContinue).Source
Try-Provider 'codex' $codex @'
$env:IRAN_LEGAL_AI_PROMPT | & $env:IRAN_LEGAL_PROVIDER_EXE exec -C $env:IRAN_LEGAL_WORKSPACE --skip-git-repo-check --ephemeral -s read-only --ignore-user-config --ignore-rules -
exit $LASTEXITCODE
'@

$claude = (Get-Command claude.exe -ErrorAction SilentlyContinue).Source
Try-Provider 'claude' $claude @'
& $env:IRAN_LEGAL_PROVIDER_EXE --safe-mode -p --permission-mode plan --tools "Read,Glob,Grep" --disallowedTools "Edit,Write,Bash" --effort high --no-session-persistence $env:IRAN_LEGAL_AI_PROMPT
exit $LASTEXITCODE
'@
$opencode = (Get-Command opencode.cmd -ErrorAction SilentlyContinue).Source
$freeModels = @(
    'opencode/muse-spark-1.2-contributor-free',
    'opencode/nemotron-3-ultra-free',
    'opencode/mimo-v2.5-free'
)
if ($opencode) {
    foreach ($model in $freeModels) {
        $scriptText = '$env:IRAN_LEGAL_AI_PROMPT | & $env:IRAN_LEGAL_PROVIDER_EXE run --pure --agent summary -m "' + $model + '" -; exit $LASTEXITCODE'
        Try-Provider $model $opencode $scriptText
    }
} else { Record-Failure 'opencode-free-models' 127 'command unavailable' }

$failure = [ordered]@{
    ok = $false
    error = [ordered]@{
        code = 'AI_PROVIDER_UNAVAILABLE'
        message = 'no configured paid or free AI provider completed the read-only Iran Legal Agent request'
    }
    approved_commit = $ApprovedCommit
    read_only = $true
    provider_timeout_seconds = $ProviderTimeoutSeconds
    provider_attempts = $attempts.ToArray()
}
[Console]::Out.WriteLine(($failure | ConvertTo-Json -Depth 12 -Compress))
exit 1
