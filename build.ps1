$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectRoot

python -m pip install --upgrade -r requirements.txt
python -m PyInstaller --noconfirm --clean --onefile --windowed --name TaskbarXiuxian --icon assets/taskbar-xiuxian.ico main.py
New-Item -ItemType Directory -Force -Path release | Out-Null
Copy-Item -Force dist/TaskbarXiuxian.exe release/TaskbarXiuxian.exe
Compress-Archive -Path release/TaskbarXiuxian.exe -DestinationPath release/TaskbarXiuxian-windows-x64.zip -Force
Write-Host "Built release/TaskbarXiuxian-windows-x64.zip"
