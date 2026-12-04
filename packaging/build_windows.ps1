$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$frontend = Join-Path $root "frontend"
$backend = Join-Path $root "backend"
$dist = Join-Path $root "dist"
$portable = Join-Path $root "Installing"
$pythonLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
if ($pythonLauncher) {
    $python = (& $pythonLauncher.Source -3.13 -c "import sys; print(sys.executable)").Trim()
    if (-not (Test-Path $python)) { throw "Python 3.13 was not found. Install Python 3.13 x64 and rerun." }
}
else {
    $pythonCommand = Get-Command python -ErrorAction Stop
    $python = $pythonCommand.Source
    $isSupportedPython = & $python -c "import sys; print(int(sys.version_info[:2] == (3, 13)))"
    if ($isSupportedPython.Trim() -ne "1") {
        throw "The build requires standard CPython 3.13 x64. Install Python 3.13 or add its launcher (py.exe) to PATH."
    }
}
$specs = Join-Path $dist "spec"
$work = Join-Path $dist "build"
New-Item -ItemType Directory -Force -Path $portable | Out-Null

Push-Location $frontend
try {
    & npm.cmd install
    if ($LASTEXITCODE -ne 0) { throw "npm install failed." }
    & npm.cmd run build
    if ($LASTEXITCODE -ne 0) { throw "Frontend build failed." }
}
finally {
    Pop-Location
}

& $python -m pip install -r (Join-Path $PSScriptRoot "requirements-build.txt")
if ($LASTEXITCODE -ne 0) { throw "Could not install packaging requirements." }

$backendRequirements = Join-Path $backend "requirements.txt"
& $python -m pip install -r $backendRequirements
if ($LASTEXITCODE -ne 0) { throw "Could not install backend runtime requirements for the standalone package." }

Push-Location $root
try {
    & $python -m PyInstaller `
        --clean `
        --noconfirm `
        --onefile `
        --console `
        --name MedConnect `
        --distpath $portable `
        --workpath $work `
        --specpath $specs `
        --add-data "$frontend\dist;frontend\dist" `
        --collect-submodules google.genai `
        --collect-data google.genai `
        --collect-all google.auth `
        --collect-all sqlalchemy `
        --collect-all passlib `
        --collect-data tzdata `
        --hidden-import uvicorn.logging `
        --hidden-import uvicorn.loops.auto `
        --hidden-import uvicorn.protocols.http.auto `
        --hidden-import uvicorn.lifespan.on `
        (Join-Path $backend "desktop_entry.py")
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }
}
finally {
    Pop-Location
}

Write-Output "Portable app: $portable\MedConnect.exe"
