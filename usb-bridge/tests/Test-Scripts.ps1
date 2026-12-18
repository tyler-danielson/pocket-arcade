$ErrorActionPreference = 'Stop'
. (Join-Path (Split-Path $PSScriptRoot -Parent) 'scripts\Common.ps1')
$script:checks = 0
function Assert-Equal($Actual, $Expected, $Name) {
    if ($Actual -cne $Expected) { throw "$Name failed. Actual: <$Actual>; expected: <$Expected>" }
    $script:checks++
}
function Assert-Throws([scriptblock]$Action, [string]$Name) {
    $threw = $false
    try { & $Action } catch { $threw = $true }
    if (-not $threw) { throw "$Name should have been rejected." }
    $script:checks++
}
Assert-UsbFreeEndpoint 'encoder-pi.example' 'arcade' 22
Assert-UsbFreeEndpoint '192.0.2.42' 'pi-user' 2222
Assert-Throws { Assert-UsbFreeEndpoint '-oProxyCommand=bad' 'arcade' 22 } 'SSH option injection'
Assert-Throws { Assert-UsbFreeEndpoint 'pi;touch /tmp/bad' 'arcade' 22 } 'Remote command injection'
Assert-Throws { Assert-UsbFreeEndpoint 'pi.example' 'user@host' 22 } 'User argument injection'
Assert-Throws { Assert-UsbFreeEndpoint 'pi.example' 'arcade' 65536 } 'Invalid port'
Assert-Equal (ConvertTo-UsbFreeShellArgument 'plain') "'plain'" 'Simple shell quote'
Assert-Equal (ConvertTo-UsbFreeShellArgument '') "''" 'Empty shell quote'
$q = [string][char]39
$expected = $q + 'a' + $q + '\' + $q + $q + 'b' + $q
Assert-Equal (ConvertTo-UsbFreeShellArgument "a'b") $expected 'Embedded single quote'
Assert-Equal (ConvertTo-UsbFreeShellArgument '$(touch /tmp/x); echo bad') "'`$(touch /tmp/x); echo bad'" 'Shell substitutions stay literal'
Assert-Throws { ConvertTo-UsbFreeShellArgument "bad`ncommand" } 'Newline in remote argument'
Assert-Throws { ConvertTo-UsbFreeShellArgument ([string][char]0) } 'NUL in remote argument'
Assert-UsbFreeTemporaryDirectory '/tmp/usb-free.aB12345678'
Assert-Throws { Assert-UsbFreeTemporaryDirectory '/tmp/usb-free.x/../../home' } 'Staging traversal'
Assert-Throws { Assert-UsbFreeTemporaryDirectory '/tmp/' } 'Overbroad cleanup'
Assert-Throws { Assert-UsbFreeTemporaryDirectory '/opt/unrelated' } 'Cleanup outside staging'
$ssh = @(Get-UsbFreeSshOptions -Port 2222)
$scp = @(Get-UsbFreeSshOptions -Port 2222 -Scp)
Assert-Equal $ssh[0] '-p' 'SSH port flag'
Assert-Equal $scp[0] '-P' 'SCP port flag'
Assert-Equal $ssh[1] '2222' 'Port argument'
foreach ($file in @('Common.ps1','Deploy-Pi.ps1','Install-AndroidApk.ps1')) {
    $errors = $null
    $tokens = $null
    $path = Join-Path (Split-Path $PSScriptRoot -Parent) ('scripts\' + $file)
    [void][Management.Automation.Language.Parser]::ParseFile($path, [ref]$tokens, [ref]$errors)
    if ($errors.Count -gt 0) { throw "Parse failure in $file`: $errors" }
    $script:checks++
}
Write-Output "PASS: $script:checks script checks. No SSH connection, driver installation, or hardware changes were made."
