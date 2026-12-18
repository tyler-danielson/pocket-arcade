#Requires -Version 5.1
<#
.SYNOPSIS
Uploads one chosen APK to the Pi and installs it on an explicitly selected, authorized Android USB device.
.EXAMPLE
.\scripts\Install-AndroidApk.ps1 -ApkPath C:\Downloads\my-app.apk -Serial YOUR_TABLET_SERIAL
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [Parameter(Mandatory = $true)][string]$ApkPath,
    [Parameter(Mandatory = $true)][ValidatePattern('^[A-Za-z0-9._:-]{1,128}$')][string]$Serial,
    [string]$HostName = 'encoder-pi.example',
    [string]$UserName = 'arcade',
    [ValidateRange(1,65535)][int]$Port = 22,
    [string]$IdentityFile
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Common.ps1')
Assert-UsbFreeEndpoint $HostName $UserName $Port
$apk = Get-Item -LiteralPath $ApkPath -ErrorAction Stop
if ($apk.PSIsContainer -or $apk.Extension -ine '.apk' -or $apk.Length -eq 0) { throw 'Select a non-empty .apk file.' }
if ($apk.Length -gt 4GB) { throw 'This uploader accepts APK files up to 4 GiB.' }
if (-not $PSCmdlet.ShouldProcess("Android device $Serial on $HostName", "Install $($apk.Name) through the Pi's USB ADB connection")) { return }
$ssh = Get-UsbFreeNativeTool 'ssh.exe'
$scp = Get-UsbFreeNativeTool 'scp.exe'
$sshOptions = @(Get-UsbFreeSshOptions -Port $Port -IdentityFile $IdentityFile)
$scpOptions = @(Get-UsbFreeSshOptions -Port $Port -IdentityFile $IdentityFile -Scp)
$inventoryText = @(& $ssh @sshOptions '-l' $UserName $HostName 'usb-free adb-list --json')
if ($LASTEXITCODE -ne 0) { throw 'ADB inventory failed. Check Pi setup, USB cable, and tablet authorization.' }
$inventory = ($inventoryText -join "`n") | ConvertFrom-Json
$selected = @($inventory.devices | Where-Object { $_.serial -ceq $Serial })
if ($selected.Count -ne 1 -or $selected[0].state -ne 'device') {
    throw 'The selected tablet is not online and authorized. Enable USB debugging and approve the Pi on the tablet first.'
}
$staging = $null
try {
    $staging = New-UsbFreeRemoteStaging -Ssh $ssh -Options $sshOptions -UserName $UserName -HostName $HostName
    & $scp @scpOptions '--' $apk.FullName ("{0}@{1}:{2}/app.apk" -f $UserName, $HostName, $staging)
    if ($LASTEXITCODE -ne 0) { throw "APK upload failed (exit $LASTEXITCODE)." }
    $remoteArgs = @('usb-free','adb-install','--serial',$Serial,'--apk',"$staging/app.apk")
    $remoteCommand = ($remoteArgs | ForEach-Object { ConvertTo-UsbFreeShellArgument $_ }) -join ' '
    & $ssh @sshOptions '-l' $UserName $HostName $remoteCommand
    if ($LASTEXITCODE -ne 0) { throw "The tablet rejected the APK installation (exit $LASTEXITCODE). Review the ADB message above." }
    Write-Host 'APK installation completed successfully.'
} finally {
    if ($staging) { Remove-UsbFreeRemoteStaging -Ssh $ssh -Options $sshOptions -UserName $UserName -HostName $HostName -Path $staging }
}
