$ErrorActionPreference='Stop'
$exe=Join-Path $PSScriptRoot 'DiskGrove.exe'
if (Test-Path -LiteralPath $exe) { Remove-Item -LiteralPath $exe }
foreach ($path in 'HKCU:\Software\Classes\Directory\shell\FolderAtlas','HKCU:\Software\Classes\Directory\Background\shell\FolderAtlas') {
    $command=Join-Path $path 'command'
    if ((Test-Path -LiteralPath $command) -and (Get-Item -LiteralPath $command).GetValue('').StartsWith('"'+$exe+'"')) {
        Remove-Item -LiteralPath $command
        Remove-Item -LiteralPath $path
    }
}
$link=Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\DiskGrove.lnk'
if (Test-Path -LiteralPath $link) { Remove-Item -LiteralPath $link }
Remove-Item -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\DiskGrove' -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $PSCommandPath
if (@(Get-ChildItem -LiteralPath $PSScriptRoot -Force).Count -eq 0) { Remove-Item -LiteralPath $PSScriptRoot }
