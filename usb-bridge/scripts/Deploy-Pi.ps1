#Requires -Version 5.1
<#
.SYNOPSIS
Copies USB Free's server to an already booted Raspberry Pi and runs its installer.
.EXAMPLE
.\scripts\Deploy-Pi.ps1 -HostName encoder-pi.example -UserName arcade -ClientIp 192.0.2.20 -InstallPackages
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [string]$HostName = 'encoder-pi.example',
    [string]$UserName = 'arcade',
    [Parameter(Mandatory = $true)][string]$ClientIp,
    [ValidateRange(1,65535)][int]$Port = 22,
    [string]$IdentityFile,
    [switch]$InstallPackages,
    [switch]$WithoutAdb
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
Assert-UsbFreeEndpoint $HostName $UserName $Port
$address = $null
if (-not [Net.IPAddress]::TryParse($ClientIp, [ref]$address) -or
    $address.AddressFamily -ne [Net.Sockets.AddressFamily]::InterNetwork -or
    $address.Equals([Net.IPAddress]::Any) -or $address.Equals([Net.IPAddress]::Broadcast) -or
    [Net.IPAddress]::IsLoopback($address) -or $address.GetAddressBytes()[0] -ge 224) {
    throw 'ClientIp must be the client computer''s ordinary LAN IPv4 address, not a subnet, loopback, or broadcast address.'
}
$piSource = Join-Path (Split-Path $PSScriptRoot -Parent) 'pi'
if (-not (Test-Path -LiteralPath (Join-Path $piSource 'setup.sh') -PathType Leaf)) { throw 'The pi/setup.sh package is missing.' }
$description = "Install USB Free on $UserName@$HostName; allow USB/IP TCP3240 only from $address; optional packages: $InstallPackages; Android ADB: $(-not $WithoutAdb)"
Write-Host $description
Write-Host 'No USB device is shared automatically. Select devices after setup.'
if (-not $PSCmdlet.ShouldProcess($HostName, $description)) { return }
$ssh = Get-UsbFreeNativeTool 'ssh.exe'
$scp = Get-UsbFreeNativeTool 'scp.exe'
$sshOptions = @(Get-UsbFreeSshOptions -Port $Port -IdentityFile $IdentityFile)
$scpOptions = @(Get-UsbFreeSshOptions -Port $Port -IdentityFile $IdentityFile -Scp)
$staging = $null
try {
    $staging = New-UsbFreeRemoteStaging -Ssh $ssh -Options $sshOptions -UserName $UserName -HostName $HostName
    & $scp @scpOptions '-r' '--' $piSource ("{0}@{1}:{2}/" -f $UserName, $HostName, $staging)
    if ($LASTEXITCODE -ne 0) { throw "Uploading the Pi package failed (exit $LASTEXITCODE)." }
    $setupArgs = @('sudo','bash',"$staging/pi/setup.sh",'install','--client-ip',$address.ToString(),'--operator',$UserName)
    if (-not $WithoutAdb) { $setupArgs += '--with-adb' }
    if ($InstallPackages) { $setupArgs += '--install-packages' }
    $remoteCommand = ($setupArgs | ForEach-Object { ConvertTo-UsbFreeShellArgument $_ }) -join ' '
    & $ssh @sshOptions '-t' '-l' $UserName $HostName $remoteCommand
    if ($LASTEXITCODE -ne 0) { throw "Pi setup failed (exit $LASTEXITCODE). Read the installer output above before retrying." }
    Write-Host 'USB Free is installed. Open a new SSH connection so any new USB permissions take effect.'
    Write-Host 'Use the Windows app to inspect devices and explicitly share a selected controller.'
} finally {
    if ($staging) { Remove-UsbFreeRemoteStaging -Ssh $ssh -Options $sshOptions -UserName $UserName -HostName $HostName -Path $staging }
}
