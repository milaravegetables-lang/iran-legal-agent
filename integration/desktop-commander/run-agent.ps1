param(
    [string]$BindingPath = "$env:LOCALAPPDATA\IranLegalProject\LOCAL-AGENT-BINDING.json"
)

$ErrorActionPreference = 'Stop'
$Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[Console]::InputEncoding = $Utf8NoBom
[Console]::OutputEncoding = $Utf8NoBom
$OutputEncoding = $Utf8NoBom
$ProgressPreference = 'SilentlyContinue'

function Emit-JsonError([string]$Code, [string]$Message, [hashtable]$Extra = @{}) {
    $payload = [ordered]@{
        ok = $false
        runtime_available = $false
        error = [ordered]@{ code = $Code; message = $Message }
        local_agent_entrypoint = 'desktop-commander'
    }
    foreach ($k in $Extra.Keys) { $payload[$k] = $Extra[$k] }
    [Console]::Out.WriteLine(($payload | ConvertTo-Json -Depth 12 -Compress))
    exit 1
}

function Require-ChildPath([string]$Path, [string]$Parent, [string]$Code) {
    $resolvedPath = [IO.Path]::GetFullPath($Path)
    $resolvedParent = [IO.Path]::GetFullPath($Parent).TrimEnd('\') + '\'
    if (-not $resolvedPath.StartsWith($resolvedParent, [StringComparison]::OrdinalIgnoreCase)) {
        Emit-JsonError $Code 'path escapes the authorized local Iran Legal Agent boundary'
    }
    return $resolvedPath
}

try {
    if (-not (Test-Path -LiteralPath $BindingPath -PathType Leaf)) {
        Emit-JsonError 'LOCAL_AGENT_BINDING_MISSING' "binding file not found: $BindingPath"
    }
    $binding = Get-Content -LiteralPath $BindingPath -Raw -Encoding UTF8 | ConvertFrom-Json
    foreach ($name in @('expected_commit','agent_root','data_root','python_exe')) {
        if (-not ($binding.PSObject.Properties.Name -contains $name) -or -not [string]$binding.$name) {
            Emit-JsonError 'LOCAL_AGENT_BINDING_INVALID' "binding field missing: $name"
        }
    }

    $localRoot = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'IranLegalProject'))
    $agentRoot = Require-ChildPath ([string]$binding.agent_root) $localRoot 'AGENT_ROOT_OUTSIDE_BOUNDARY'
    $dataRoot = Require-ChildPath ([string]$binding.data_root) $localRoot 'DATA_ROOT_OUTSIDE_BOUNDARY'
    $pythonExe = Require-ChildPath ([string]$binding.python_exe) $localRoot 'PYTHON_OUTSIDE_BOUNDARY'
    if (-not (Test-Path -LiteralPath $agentRoot -PathType Container)) { Emit-JsonError 'AGENT_ROOT_MISSING' $agentRoot }
    if (-not (Test-Path -LiteralPath $pythonExe -PathType Leaf)) { Emit-JsonError 'PYTHON_MISSING' $pythonExe }

    $git = (Get-Command git -ErrorAction Stop).Source
    $actualCommit = (& $git -C $agentRoot rev-parse HEAD 2>$null).Trim()
    if ($LASTEXITCODE -ne 0 -or $actualCommit -ne [string]$binding.expected_commit) {
        Emit-JsonError 'AGENT_COMMIT_MISMATCH' 'deployed Git commit does not match the approved binding' @{
            expected_commit = [string]$binding.expected_commit; actual_commit = $actualCommit
        }
    }

    $dirty = @(& $git -C $agentRoot status --porcelain=v1 2>$null)
    if ($LASTEXITCODE -ne 0 -or $dirty.Count -ne 0) {
        Emit-JsonError 'AGENT_WORKTREE_DIRTY' 'deployed Agent worktree is not clean'
    }

    $candidateRoot = Join-Path $agentRoot 'stages\iran-legal-gate0-position-recomposition-candidate'
    $reconciliationSrc = Join-Path $candidateRoot 'reconciliation\src'
    $runtimeSrc = Join-Path $candidateRoot 'runtime\src'
    $baselineRoot = Join-Path $agentRoot 'workspace'
    $manifestPath = Join-Path $baselineRoot 'runtime\current-source-manifest.json'
    foreach ($p in @($candidateRoot,$reconciliationSrc,$runtimeSrc,$baselineRoot,$manifestPath)) {
        if (-not (Test-Path -LiteralPath $p)) { Emit-JsonError 'LOCAL_AGENT_PAYLOAD_MISSING' $p }
    }

        $inputStream = [Console]::OpenStandardInput()
    $memory = New-Object System.IO.MemoryStream
    $inputStream.CopyTo($memory)
    $rawBytes = $memory.ToArray()
    try {
        $StrictUtf8 = New-Object System.Text.UTF8Encoding($false, $true)
        $raw = $StrictUtf8.GetString($rawBytes)
    } catch {
        Emit-JsonError 'INVALID_UTF8' 'stdin must be valid UTF-8 JSON'
    }
    if (-not $raw.Trim()) { Emit-JsonError 'EMPTY_INPUT' 'no JSON request on stdin' }
    try { $request = $raw | ConvertFrom-Json } catch {
        Emit-JsonError 'INVALID_JSON' $_.Exception.Message
    }
    if (-not $request.operation -or -not ($request.operation -is [string])) {
        Emit-JsonError 'MALFORMED_REQUEST' 'operation must be a string'
    }
    $allowed = @('verify','binding_check','case_create','case_read','document_register','evidence_register','workflow_select','case_analyze','inference_assess','position_assess','predraft_check','ai_query')
    if ($allowed -notcontains [string]$request.operation) {
        Emit-JsonError 'OPERATION_DENIED' ('unsupported operation: ' + [string]$request.operation)
    }

    function Invoke-Runtime([string]$RequestJson) {
        $psi = New-Object System.Diagnostics.ProcessStartInfo
        $psi.FileName = $pythonExe
        $psi.UseShellExecute = $false
        $psi.RedirectStandardInput = $true
        $psi.RedirectStandardOutput = $true
        $psi.RedirectStandardError = $true
        $psi.CreateNoWindow = $true
        $psi.WorkingDirectory = $agentRoot
        $qData = '"' + $dataRoot.Replace('"','\"') + '"'
        $qBase = '"' + $baselineRoot.Replace('"','\"') + '"'
        $qManifest = '"' + $manifestPath.Replace('"','\"') + '"'
        $psi.Arguments = "-m iran_legal_reconciliation.runtime_entry $qData $qBase $qManifest"
        $psi.EnvironmentVariables['PYTHONDONTWRITEBYTECODE'] = '1'
        $psi.EnvironmentVariables['PYTHONPATH'] = $reconciliationSrc + [IO.Path]::PathSeparator + $runtimeSrc
        $psi.EnvironmentVariables['PYTHONIOENCODING'] = 'utf-8'
        $utf8 = New-Object System.Text.UTF8Encoding($false)
        if ($psi.PSObject.Properties.Name -contains 'StandardInputEncoding') { $psi.StandardInputEncoding = $utf8 }
        if ($psi.PSObject.Properties.Name -contains 'StandardOutputEncoding') { $psi.StandardOutputEncoding = $utf8 }
        if ($psi.PSObject.Properties.Name -contains 'StandardErrorEncoding') { $psi.StandardErrorEncoding = $utf8 }
        $proc = New-Object System.Diagnostics.Process
        $proc.StartInfo = $psi
        if (-not $proc.Start()) { throw 'failed to start Iran Legal runtime process' }
        $requestBytes = $utf8.GetBytes($RequestJson)
        $proc.StandardInput.BaseStream.Write($requestBytes, 0, $requestBytes.Length)
        $proc.StandardInput.BaseStream.Flush()
        $proc.StandardInput.Close()
        $stdout = $proc.StandardOutput.ReadToEnd()
        $stderr = $proc.StandardError.ReadToEnd()
        $proc.WaitForExit()
        return [ordered]@{ exit_code = $proc.ExitCode; stdout = $stdout; stderr = $stderr }
    }

    function Invoke-AI([string]$Question) {
        $aiScript = Join-Path $PSScriptRoot 'invoke-ai.ps1'
        if (-not (Test-Path -LiteralPath $aiScript -PathType Leaf)) { throw 'invoke-ai.ps1 is missing' }
        $psi = New-Object System.Diagnostics.ProcessStartInfo
        $psi.FileName = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
        $psi.UseShellExecute = $false
        $psi.RedirectStandardInput = $true
        $psi.RedirectStandardOutput = $true
        $psi.RedirectStandardError = $true
        $psi.CreateNoWindow = $true
        $psi.WorkingDirectory = Join-Path $agentRoot 'workspace'
        $qScript = '"' + $aiScript.Replace('"','\"') + '"'
        $qWorkspace = '"' + (Join-Path $agentRoot 'workspace').Replace('"','\"') + '"'
        $psi.Arguments = "-NoProfile -ExecutionPolicy Bypass -File $qScript -WorkspaceRoot $qWorkspace -ApprovedCommit $($binding.expected_commit)"
        $utf8 = New-Object System.Text.UTF8Encoding($false)
        if ($psi.PSObject.Properties.Name -contains 'StandardInputEncoding') { $psi.StandardInputEncoding = $utf8 }
        if ($psi.PSObject.Properties.Name -contains 'StandardOutputEncoding') { $psi.StandardOutputEncoding = $utf8 }
        if ($psi.PSObject.Properties.Name -contains 'StandardErrorEncoding') { $psi.StandardErrorEncoding = $utf8 }
        $proc = New-Object System.Diagnostics.Process; $proc.StartInfo = $psi
        if (-not $proc.Start()) { throw 'failed to start AI provider router' }
        $questionBytes = $utf8.GetBytes($Question)
        $proc.StandardInput.BaseStream.Write($questionBytes, 0, $questionBytes.Length)
        $proc.StandardInput.BaseStream.Flush()
        $proc.StandardInput.Close()
        $stdout = $proc.StandardOutput.ReadToEnd(); $stderr = $proc.StandardError.ReadToEnd(); $proc.WaitForExit()
        return [ordered]@{ exit_code=$proc.ExitCode; stdout=$stdout; stderr=$stderr }
    }
    New-Item -ItemType Directory -Force -Path $dataRoot | Out-Null
    $preflightPayload = [ordered]@{
        operation = 'binding_check'
        payload = [ordered]@{
            legal_baseline_root = $baselineRoot
            manifest_path = $manifestPath
        }
    } | ConvertTo-Json -Depth 8 -Compress
    $preflight = Invoke-Runtime $preflightPayload
    if ($preflight.exit_code -ne 0) {
        Emit-JsonError 'LEGAL_BASELINE_BINDING_FAILED' 'runtime binding preflight failed' @{
            runtime_stderr = $preflight.stderr.Trim(); expected_commit = [string]$binding.expected_commit
        }
    }
    try { $preflightJson = $preflight.stdout | ConvertFrom-Json } catch {
        Emit-JsonError 'RUNTIME_OUTPUT_INVALID' 'binding preflight returned invalid JSON'
    }
    if (-not $preflightJson.ok) {
        Emit-JsonError 'LEGAL_BASELINE_BINDING_FAILED' 'legal baseline did not verify' @{
            runtime_response = $preflightJson; expected_commit = [string]$binding.expected_commit
        }
    }

    if ([string]$request.operation -eq 'ai_query') {
        $question = $null
        if ($request.payload -and ($request.payload.PSObject.Properties.Name -contains 'question')) {
            $question = [string]$request.payload.question
        }
        if (-not $question -or -not $question.Trim()) {
            Emit-JsonError 'MALFORMED_AI_QUERY' 'payload.question is required'
        }
        $aiResult = Invoke-AI $question
        try { $response = $aiResult.stdout | ConvertFrom-Json } catch {
            Emit-JsonError 'AI_OUTPUT_INVALID' 'AI provider router returned invalid JSON' @{ ai_stderr = $aiResult.stderr.Trim() }
        }
        $response | Add-Member -NotePropertyName local_agent_entrypoint -NotePropertyValue 'desktop-commander' -Force
        $response | Add-Member -NotePropertyName local_agent_commit -NotePropertyValue ([string]$binding.expected_commit) -Force
        $response | Add-Member -NotePropertyName local_agent_binding_verified -NotePropertyValue $true -Force
        $response | Add-Member -NotePropertyName legal_baseline_binding_verified -NotePropertyValue $true -Force
        $response | Add-Member -NotePropertyName local_agent_live_external_actions -NotePropertyValue $false -Force
        [Console]::Out.WriteLine(($response | ConvertTo-Json -Depth 64 -Compress))
        if ($aiResult.exit_code -eq 0 -and $response.ok) { exit 0 }
        exit 1
    }
    if ([string]$request.operation -eq 'binding_check') {
        $runtimeResult = $preflight
        $response = $preflightJson
    } else {
        $runtimeResult = Invoke-Runtime $raw
        try { $response = $runtimeResult.stdout | ConvertFrom-Json } catch {
            Emit-JsonError 'RUNTIME_OUTPUT_INVALID' 'runtime returned invalid JSON' @{ runtime_stderr = $runtimeResult.stderr.Trim() }
        }
    }

    $response | Add-Member -NotePropertyName local_agent_entrypoint -NotePropertyValue 'desktop-commander' -Force
    $response | Add-Member -NotePropertyName local_agent_commit -NotePropertyValue ([string]$binding.expected_commit) -Force
    $response | Add-Member -NotePropertyName local_agent_binding_verified -NotePropertyValue $true -Force
    $response | Add-Member -NotePropertyName legal_baseline_binding_verified -NotePropertyValue $true -Force
    $response | Add-Member -NotePropertyName local_agent_live_external_actions -NotePropertyValue $false -Force
    if ($runtimeResult.stderr.Trim()) {
        $response | Add-Member -NotePropertyName runtime_stderr_present -NotePropertyValue $true -Force
    }
    [Console]::Out.WriteLine(($response | ConvertTo-Json -Depth 64 -Compress))
    if ($runtimeResult.exit_code -eq 0 -and $response.ok) { exit 0 }
    exit 1
} catch {
    Emit-JsonError 'LOCAL_AGENT_ENTRYPOINT_FAILED' $_.Exception.Message
}
