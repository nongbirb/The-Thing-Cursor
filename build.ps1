# Builds dist\MeowCursor.exe with the C# compiler that ships inside Windows. Nothing to install.
#   .\build.ps1          the app
#   .\build.ps1 -Test    also builds and runs the tests
#   .\build.ps1 -Tools   also builds dist\Tools.exe (icon, README pictures) and dist\LiveCheck.exe (drives the real mouse)
param([switch]$Test, [switch]$Tools, [string]$Out)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$net = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
$csc = Join-Path $net 'csc.exe'
if (-not (Test-Path $csc)) { throw '.NET Framework 4.8 was not found. It is part of Windows 10 and 11.' }
$dist = if ($Out) { $Out } else { Join-Path $root 'dist' }
New-Item -ItemType Directory -Force $dist | Out-Null
$refs = 'System.dll', 'System.Core.dll', 'System.Drawing.dll', 'System.Windows.Forms.dll', 'System.Xaml.dll', 'System.Xml.dll', 'WPF\WindowsBase.dll', 'WPF\PresentationCore.dll', 'WPF\PresentationFramework.dll', 'WPF\UIAutomationTypes.dll', 'WPF\UIAutomationProvider.dll' |
    ForEach-Object { '/r:' + (Join-Path $net $_) }
$common = @('/nologo', '/noconfig', '/platform:x64', '/optimize+', '/warn:4', '/codepage:65001') + $refs + @(
    "/resource:$root\assets\cat3d.bin,cat3d.bin", "/resource:$root\assets\chiikawa3d.bin,chiikawa3d.bin",
    "/resource:$root\assets\hachiware3d.bin,hachiware3d.bin", "/resource:$root\assets\usagi3d.bin,usagi3d.bin",
    "/resource:$root\assets\nyaoha3d.bin,nyaoha3d.bin", "/resource:$root\assets\rowlet3d.bin,rowlet3d.bin",
    "/resource:$root\assets\ditto3d.bin,ditto3d.bin",
    "/resource:$root\assets\voice.bin,voice.bin", "/resource:$root\assets\app.ico,app.ico", "/resource:$root\src\MainWindow.xaml,MainWindow.xaml")
$src = (Get-ChildItem "$root\src\*.cs").FullName

function Invoke-Csc([string[]]$more) { & $csc ($common + $more); if ($LASTEXITCODE -ne 0) { throw "csc failed ($LASTEXITCODE)" } }

Invoke-Csc (@('/target:winexe', '/main:MeowCursor.Program', "/win32icon:$root\assets\app.ico", "/win32manifest:$root\src\app.manifest", "/out:$dist\MeowCursor.exe") + $src)
Write-Host "dist\MeowCursor.exe  $([math]::Round((Get-Item "$dist\MeowCursor.exe").Length / 1MB, 1)) MB"
if ($Tools) {
    Invoke-Csc (@('/target:exe', '/main:MeowCursor.Tools', "/win32manifest:$root\src\app.manifest", "/out:$dist\Tools.exe") + $src + "$root\tests\Tools.cs")
    Invoke-Csc (@('/target:exe', '/main:MeowCursor.LiveCheck', "/win32manifest:$root\src\app.manifest", "/out:$dist\LiveCheck.exe") + $src + "$root\tests\LiveCheck.cs") }
if ($Test) {
    Invoke-Csc (@('/target:exe', '/main:MeowCursor.Tests', "/out:$dist\Tests.exe") + $src + "$root\tests\Tests.cs")
    & "$dist\Tests.exe"; if ($LASTEXITCODE -ne 0) { throw 'tests failed' }
}
