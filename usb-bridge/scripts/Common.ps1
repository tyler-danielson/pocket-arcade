Set-StrictMode -Version Latest

function Assert-UsbFreeEndpoint {
    param([string]$HostName, [string]$UserName, [int]$Port = 22)
    if ($HostName -notmatch '^[A-Za-z0-9][A-Za-z0-9.-]{0,252}$' -or $HostName.Contains('..')) {
        throw 'Use a hostname or IPv4 address for the Pi, without a username, URL, or shell characters.'
    }
    if ($UserName -notmatch '^[a-z_][a-z0-9_-]{0,31}$') {
        throw 'Enter the Linux username created in Raspberry Pi Imager.'
    }
    if ($Port -lt 1 -or $Port -gt 65535) { throw 'SSH port must be between 1 and 65535.' }
}

function ConvertTo-UsbFreeShellArgument {
    param([AllowEmptyString()][string]$Value)
    if ($Value.IndexOf([char]0) -ge 0 -or $Value.Contains("`r") -or $Value.Contains("`n")) {
        throw 'A remote argument must not contain a NUL or line break.'
    }
    $quote = [string][char]39
    return $quote + $Value.Replace($quote, $quote + '\' + $quote + $quote) + $quote
}

function Get-UsbFreeSshOptions {
    param([int]$Port = 22, [string]$IdentityFile, [switch]$Scp)
    $portFlag = if ($Scp) { '-P' } else { '-p' }
    $options = @($portFlag, [string]$Port, '-o', 'ConnectTimeout=10', '-o', 'StrictHostKeyChecking=ask', '-o', 'ServerAliveInterval=15', '-o', 'ServerAliveCountMax=2')
    if ($IdentityFile) {
        $key = Get-Item -LiteralPath $IdentityFile -ErrorAction Stop
        if ($key.PSIsContainer) { throw 'The SSH identity must be a private-key file.' }
        $options += @('-i', $key.FullName)
    }
    return $options
}

function Assert-UsbFreeTemporaryDirectory {
    param([string]$Path)
    if ($Path -notmatch '^/tmp/usb-free\.[A-Za-z0-9]{10}$') {
        throw 'The Pi returned an unexpected staging path. No upload or cleanup was attempted.'
    }
}

function Get-UsbFreeNativeTool {
    param([ValidateSet('ssh.exe','scp.exe')][string]$Name)
    $command = Get-Command $Name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $command) { throw "$Name is missing. Install the Windows OpenSSH Client optional feature first." }
    return $command.Source
}

function New-UsbFreeRemoteStaging {
    param([string]$Ssh, [string[]]$Options, [string]$UserName, [string]$HostName)
    $command = "umask 077`nmktemp -d -- /tmp/usb-free.XXXXXXXXXX"
    $lines = @(& $Ssh @Options '-l' $UserName $HostName $command)
    if ($LASTEXITCODE -ne 0) { throw "SSH could not create a staging directory (exit $LASTEXITCODE)." }
    $path = ($lines -join "`n").Trim()
    Assert-UsbFreeTemporaryDirectory $path
    return $path
}

function Remove-UsbFreeRemoteStaging {
    param([string]$Ssh, [string[]]$Options, [string]$UserName, [string]$HostName, [string]$Path)
    Assert-UsbFreeTemporaryDirectory $Path
    $command = 'rm -rf -- ' + (ConvertTo-UsbFreeShellArgument $Path)
    & $Ssh @Options '-o' 'BatchMode=yes' '-l' $UserName $HostName $command
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "Could not remove the temporary upload directory $Path on the Pi. Remove that exact directory after checking it."
    }
}
