$ErrorActionPreference = 'Stop'
$Python = Join-Path $env:LOCALAPPDATA 'OpenCADSymbolAutoTag\app\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $Python)) { throw 'Install the OpenCAD Symbol AutoTag extension first.' }
& $Python (Join-Path $PSScriptRoot 'import_rules.py') --package $PSScriptRoot
if ($LASTEXITCODE -ne 0) { throw 'Rules import failed.' }
Write-Output 'Rules merged. Existing prefixes were retained. Select the extracted library in OpenCAD Libraries.'
