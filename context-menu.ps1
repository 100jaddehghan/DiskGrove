param([switch]$Uninstall)
$ErrorActionPreference = 'Stop'
$entries = [ordered]@{
    'Directory\shell\FolderAtlas' = '%1'
    'Directory\Background\shell\FolderAtlas' = '%V'
}
$classes = 'HKCU:\Software\Classes'
if (-not $Uninstall) {
    $runner = & python -c 'import sys; from pathlib import Path; import PyQt6; print(Path(sys.executable).with_name("pythonw.exe"))'
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $runner -PathType Leaf)) {
        throw 'Install Python and the dependencies from requirements.txt first.'
    }
    $app = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'app.py')).Path
}
foreach ($entry in $entries.GetEnumerator()) {
    $path = Join-Path $classes $entry.Key
    if ($Uninstall) {
        $command = Join-Path $path 'command'
        if (Test-Path -LiteralPath $command) { Remove-Item -LiteralPath $command }
        if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path }
        continue
    }
    New-Item -Path $path -Force | Out-Null
    Set-Item -LiteralPath $path -Value 'Open in DiskGrove'
    New-ItemProperty -LiteralPath $path -Name Icon -Value (Join-Path $PSScriptRoot 'diskgrove.ico') -Force | Out-Null
    $command = Join-Path $path 'command'
    New-Item -Path $command -Force | Out-Null
    Set-Item -LiteralPath $command -Value ('"{0}" "{1}" "{2}."' -f $runner,$app,($entry.Value + '\'))
}
if ($Uninstall) { 'DiskGrove context menu removed.' } else { 'DiskGrove context menu installed.' }
