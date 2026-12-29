param([switch]$InstallDependencies)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectRoot

if ($InstallDependencies) {
    python -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
}
python -c 'import PySide6, PyInstaller'
if ($LASTEXITCODE -ne 0) { throw 'Build dependencies are missing. Run ./build.ps1 -InstallDependencies first.' }
python -m PyInstaller --noconfirm --clean --onefile --windowed --name TaskbarXiuxian --icon assets/taskbar-xiuxian.ico main.py
if ($LASTEXITCODE -ne 0) { throw 'Portable executable build failed.' }
New-Item -ItemType Directory -Force -Path release, portable | Out-Null
Copy-Item -Force dist/TaskbarXiuxian.exe portable/TaskbarXiuxian.exe
$instructions = Join-Path $projectRoot (([char]0x4f7f) + ([char]0x7528) + ([char]0x8bf4) + ([char]0x660e) + '.txt')
$portableInstructions = Join-Path $projectRoot 'portable/README.txt'
Copy-Item -LiteralPath $instructions -Destination $portableInstructions -Force
$archive = Join-Path $projectRoot 'release/TaskbarXiuxian-portable-windows-x64.zip'
Compress-Archive -Path portable/TaskbarXiuxian.exe, $portableInstructions -DestinationPath $archive -Force
Write-Host "Built $archive"
