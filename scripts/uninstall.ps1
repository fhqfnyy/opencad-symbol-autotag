$ErrorActionPreference = 'Stop'
$Root = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'OpenCADSymbolAutoTag'))
$AppRoot = [IO.Path]::GetFullPath((Join-Path $Root 'app'))
$DataRoot = Join-Path $Root 'data'
if (Test-Path -LiteralPath $DataRoot) { Set-Content -LiteralPath (Join-Path $DataRoot 'paused.flag') -Value 'paused' }
# Stop only this installation's executable/module combination; never other Python processes.
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe'" | ForEach-Object {
    if ($_.ExecutablePath -and $_.ExecutablePath.StartsWith($AppRoot + '\', [StringComparison]::OrdinalIgnoreCase) -and $_.CommandLine -match '-m\s+opencad_autotag\b') {
        Stop-Process -Id $_.ProcessId -ErrorAction SilentlyContinue
    }
}
$Startup = Join-Path ([Environment]::GetFolderPath('Startup')) 'OpenCAD Symbol AutoTag.lnk'
if (Test-Path -LiteralPath $Startup) { Remove-Item -LiteralPath $Startup }
$MenuDir = Join-Path ([Environment]::GetFolderPath('Programs')) 'OpenCAD Symbol AutoTag'
$ManagerLink = Join-Path $MenuDir 'Manage numbering.lnk'
if (Test-Path -LiteralPath $ManagerLink) { Remove-Item -LiteralPath $ManagerLink }
if ((Test-Path -LiteralPath $MenuDir) -and -not (Get-ChildItem -LiteralPath $MenuDir -Force)) { Remove-Item -LiteralPath $MenuDir }
# Fixed absolute app directory is checked immediately before recursive removal. Rules/library copies stay.
if ($AppRoot -ne (Join-Path $Root 'app') -or -not $AppRoot.StartsWith($Root + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Unsafe application path.' }
if (Test-Path -LiteralPath $AppRoot) { Remove-Item -LiteralPath $AppRoot -Recurse -Force }
Write-Output 'Uninstalled. Rules and prepared symbol libraries were retained.'
