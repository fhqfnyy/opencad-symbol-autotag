param([string]$Python = 'python', [switch]$NoStart)
$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$AppRoot = Join-Path $env:LOCALAPPDATA 'OpenCADSymbolAutoTag\app'
$Venv = Join-Path $AppRoot '.venv'
& $Python -c 'import sys; assert sys.version_info >= (3,10), "Python 3.10+ required"'
if ($LASTEXITCODE -ne 0) { throw 'Python 3.10+ is required.' }
New-Item -ItemType Directory -Path $AppRoot -Force | Out-Null
& $Python -m venv $Venv
if ($LASTEXITCODE -ne 0) { throw 'Could not create virtual environment.' }
$PythonExe = Join-Path $Venv 'Scripts\python.exe'
$PythonwExe = Join-Path $Venv 'Scripts\pythonw.exe'
& $PythonExe -m pip install "${RepoRoot}[library]"
if ($LASTEXITCODE -ne 0) { throw 'Package installation failed.' }
& $PythonExe -m opencad_autotag init
if ($LASTEXITCODE -ne 0) { throw 'Configuration initialization failed.' }
$Shell = New-Object -ComObject WScript.Shell
$Startup = Join-Path ([Environment]::GetFolderPath('Startup')) 'OpenCAD Symbol AutoTag.lnk'
$Link = $Shell.CreateShortcut($Startup)
$Link.TargetPath = $PythonwExe
$Link.Arguments = '-m opencad_autotag run'
$Link.WorkingDirectory = $AppRoot
$Link.WindowStyle = 7
$Link.Description = 'Local OpenCAD symbol identifier observer'
$Link.Save()
$MenuDir = Join-Path ([Environment]::GetFolderPath('Programs')) 'OpenCAD Symbol AutoTag'
New-Item -ItemType Directory -Path $MenuDir -Force | Out-Null
$Manager = $Shell.CreateShortcut((Join-Path $MenuDir 'Manage numbering.lnk'))
$Manager.TargetPath = $PythonwExe
$Manager.Arguments = '-m opencad_autotag manage'
$Manager.WorkingDirectory = $AppRoot
$Manager.Save()
if (-not $NoStart) { Start-Process -FilePath $PythonwExe -ArgumentList @('-m','opencad_autotag','run') -WindowStyle Hidden }
Write-Output "Installed. CLI: $PythonExe -m opencad_autotag"
Write-Output 'Next: prepare-library <source-DXF-folder> <new-output-folder>, then add the output folder to OpenCAD Libraries.'
