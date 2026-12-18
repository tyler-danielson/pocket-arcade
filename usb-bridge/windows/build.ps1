[CmdletBinding()]
param([switch]$SkipTests)
$ErrorActionPreference = 'Stop'
$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path -LiteralPath $compiler)) { throw 'The 64-bit .NET Framework 4.x C# compiler is required.' }
$output = Join-Path $PSScriptRoot 'bin'
New-Item -ItemType Directory -Path $output -Force | Out-Null
$references = @('/r:System.dll','/r:System.Core.dll','/r:System.Windows.Forms.dll','/r:System.Drawing.dll','/r:System.Web.Extensions.dll','/r:System.Xml.dll')
$source = @((Join-Path $PSScriptRoot 'src\UsbFree.Core.cs'), (Join-Path $PSScriptRoot 'src\UsbFree.App.cs'))
& $compiler /nologo /target:winexe /platform:x64 /optimize+ /warn:4 "/win32manifest:$(Join-Path $PSScriptRoot 'app.manifest')" "/out:$(Join-Path $output 'USB-Free.exe')" @references @source
if ($LASTEXITCODE -ne 0) { throw 'Windows application build failed.' }
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'app.config') -Destination (Join-Path $output 'USB-Free.exe.config') -Force
if (-not $SkipTests) {
    & $compiler /nologo /target:exe /platform:x64 /optimize+ /warn:4 "/out:$(Join-Path $output 'UsbFree.Tests.exe')" @references (Join-Path $PSScriptRoot 'src\UsbFree.Core.cs') (Join-Path $PSScriptRoot 'tests\CoreTests.cs')
    if ($LASTEXITCODE -ne 0) { throw 'Core test build failed.' }
    & (Join-Path $output 'UsbFree.Tests.exe')
    if ($LASTEXITCODE -ne 0) { throw 'Core tests failed.' }
    $smoke = Start-Process -FilePath (Join-Path $output 'USB-Free.exe') -ArgumentList '--smoke-test' -PassThru -Wait -WindowStyle Hidden
    if ($smoke.ExitCode -ne 0) { throw 'Desktop startup smoke test failed.' }
}
Write-Output (Join-Path $output 'USB-Free.exe')
