$ErrorActionPreference = "Stop"
$scriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$director = Join-Path $scriptRoot "case_director.py"
$preferredPython = Join-Path $env:LOCALAPPDATA "IranLegalProject\venv\Scripts\python.exe"
if (Test-Path $preferredPython) { $python = $preferredPython } else { $python = (Get-Command python.exe -ErrorAction Stop).Source }
$utf8Strict = New-Object System.Text.UTF8Encoding($false, $true)
$inputStream = [Console]::OpenStandardInput()
$memory = New-Object System.IO.MemoryStream
$inputStream.CopyTo($memory)
$inputBytes = $memory.ToArray()
[void]$utf8Strict.GetString($inputBytes)
$token = [Guid]::NewGuid().ToString("N")
$inputFile = Join-Path $env:TEMP ("iran-legal-director-in-" + $token + ".json")
$outputFile = Join-Path $env:TEMP ("iran-legal-director-out-" + $token + ".json")
try {
    [IO.File]::WriteAllBytes($inputFile, $inputBytes)
    & $python $director --input-file $inputFile --output-file $outputFile
    $exitCode = $LASTEXITCODE
    if (-not (Test-Path $outputFile)) { throw "DIRECTOR_OUTPUT_MISSING" }
    $outputBytes = [IO.File]::ReadAllBytes($outputFile)
    $stdout = [Console]::OpenStandardOutput()
    $stdout.Write($outputBytes, 0, $outputBytes.Length)
    $stdout.Flush()
    exit $exitCode
}
finally {
    Remove-Item -LiteralPath $inputFile -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $outputFile -Force -ErrorAction SilentlyContinue
}