param(
    [Parameter(Mandatory = $true)]
    [string]$SourceDir,

    [string]$DeployRoot = "C:\apps\CylinderTracker",
    [int]$Port = 5001
)

$ErrorActionPreference = "Stop"

Write-Host "[Deploy] SourceDir=$SourceDir"
Write-Host "[Deploy] DeployRoot=$DeployRoot"
Write-Host "[Deploy] Port=$Port"

if (-not (Test-Path $SourceDir)) {
    throw "Source directory not found: $SourceDir"
}

$null = New-Item -ItemType Directory -Path $DeployRoot -Force
$null = New-Item -ItemType Directory -Path (Join-Path $DeployRoot "instance") -Force
$null = New-Item -ItemType Directory -Path (Join-Path $DeployRoot "static\uploads\tasks") -Force
$null = New-Item -ItemType Directory -Path (Join-Path $DeployRoot "logs") -Force

Write-Host "[Deploy] Syncing files with robocopy..."
robocopy $SourceDir $DeployRoot /E /R:2 /W:2 /NFL /NDL /NP /NJH /NJS `
    /XD ".git" "venv" "__pycache__" "instance" "static\uploads\tasks" `
    /XF ".env"

$robocopyExitCode = $LASTEXITCODE
if ($robocopyExitCode -ge 8) {
    throw "robocopy failed with exit code: $robocopyExitCode"
}

$venvPython = Join-Path $DeployRoot "venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "[Deploy] Creating virtual environment..."
    python -m venv (Join-Path $DeployRoot "venv")
}

if (-not (Test-Path $venvPython)) {
    throw "Python venv creation failed. Ensure python is installed and available in PATH."
}

Write-Host "[Deploy] Installing dependencies..."
& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -r (Join-Path $DeployRoot "requirements.txt")
& $venvPython -m pip install waitress

$envFile = Join-Path $DeployRoot ".env"
if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $DeployRoot ".env.example") $envFile -Force
    throw ".env was missing. A template has been created at $envFile. Fill it and re-run deploy."
}

Write-Host "[Deploy] Stopping existing process on port $Port (if any)..."
$listeners = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($listeners) {
    $processIds = $listeners | Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($procId in $processIds) {
        if ($procId -and $procId -ne 0) {
            Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
        }
    }
}

$waitressExe = Join-Path $DeployRoot "venv\Scripts\waitress-serve.exe"
if (-not (Test-Path $waitressExe)) {
    throw "waitress-serve.exe not found at $waitressExe"
}

Write-Host "[Deploy] Starting service with waitress..."
Start-Process -FilePath $waitressExe `
    -ArgumentList @("--host=0.0.0.0", "--port=$Port", "wsgi:app") `
    -WorkingDirectory $DeployRoot `
    -WindowStyle Hidden

Write-Host "[Deploy] Verifying health endpoint..."
Start-Sleep -Seconds 2
$healthUrl = "http://127.0.0.1:$Port/healthz"
try {
    $resp = Invoke-WebRequest -Uri $healthUrl -UseBasicParsing -TimeoutSec 8
    if ($resp.StatusCode -ne 200) {
        throw "Health check failed, status code: $($resp.StatusCode)"
    }
}
catch {
    throw "Service started but health check failed at $healthUrl. Error: $($_.Exception.Message)"
}

Write-Host "[Deploy] Completed. App is healthy at $healthUrl"
