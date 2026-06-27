$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectRoot

$systemPython = (Get-Command python.exe -ErrorAction SilentlyContinue).Source
if (-not $systemPython) {
    $systemPython = (Get-Command python -ErrorAction SilentlyContinue).Source
}
if (-not $systemPython) {
    $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        $systemPython = $pyLauncher.Source
    }
}

$venvCreator = $null
if ($systemPython -and $systemPython -notmatch 'py\.exe$') {
    $venvCreator = @($systemPython, '-m', 'venv', '.venv')
} else {
    $venvCreator = @('py', '-3.11', '-m', 'venv', '.venv')
}

$venvPath = Join-Path $projectRoot '.venv'
$activateScript = Join-Path $venvPath 'Scripts\Activate.ps1'
$pythonExe = Join-Path $venvPath 'Scripts\python.exe'

if (-not (Test-Path $activateScript)) {
    Write-Host 'Creating virtual environment...'
    if (Test-Path $venvPath) {
        Remove-Item $venvPath -Recurse -Force
    }
    & $venvCreator[0] @($venvCreator[1..($venvCreator.Count - 1)])
}

. $activateScript

Write-Host 'Installing required packages...'
& $pythonExe -m pip install --upgrade pip
& $pythonExe -m pip install -r requirements.txt

Write-Host 'Starting the FastAPI backend...'
Start-Process -FilePath $pythonExe -ArgumentList 'run.py' -PassThru | Out-Null

Start-Sleep -Seconds 3
Start-Process 'http://127.0.0.1:5000'

Write-Host ''
Write-Host 'Frontend is served by the FastAPI backend at http://127.0.0.1:5000'
Write-Host 'Press Ctrl+C in the backend window to stop the app.'