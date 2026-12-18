param(
    [Parameter(Mandatory=$true)][string]$JdkHome,
    [Parameter(Mandatory=$true)][string]$BuildTools,
    [Parameter(Mandatory=$true)][string]$AndroidJar,
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [Parameter(Mandatory=$true)][string]$KeyStore,
    [Parameter(Mandatory=$true)][string]$PasswordFile,
    [string]$KeyAlias='arcade-companion',
    [string]$DefaultServer,
    [string[]]$PreviousServer=@(),
    [switch]$DebugWebView
)
$ErrorActionPreference='Stop'
function Invoke-Build([string]$Tool,[string[]]$Arguments) {
    & $Tool @Arguments
    if($LASTEXITCODE -ne 0){throw "Build failed: $Tool"}
}
$java=Join-Path $JdkHome 'bin\java.exe'
$javac=Join-Path $JdkHome 'bin\javac.exe'
$jar=Join-Path $JdkHome 'bin\jar.exe'
$classes=Join-Path $OutputDirectory 'classes'
$dex=Join-Path $OutputDirectory 'dex'
New-Item -ItemType Directory -Path $classes,$dex -Force | Out-Null
$manifest=Join-Path $OutputDirectory 'AndroidManifest.xml'
$xml=[IO.File]::ReadAllText((Join-Path $PSScriptRoot 'AndroidManifest.xml'))
if ($PreviousServer.Count -and !$DefaultServer) {throw 'PreviousServer requires DefaultServer.'}
if ($DefaultServer) {
    $servers = @($DefaultServer) + $PreviousServer
    foreach ($server in $servers) {
        $uri=$null
        if (![Uri]::TryCreate($server,[UriKind]::Absolute,[ref]$uri) -or
            $uri.Scheme -notin 'http','https' -or !$uri.Host -or $uri.UserInfo -or
            $uri.PathAndQuery -ne '/' -or $uri.Fragment -or $uri.Port -eq 0 -or
            $server -notmatch '^https?://[a-zA-Z0-9.:\[\]-]+/?$') {
            throw 'Enter a server origin without credentials, path or query.'
        }
    }
    # Only the private build receives deployment addresses. Never include a password or token.
    $metadata='<meta-data android:name="companion.servers" android:value="'+($servers -join ',')+'" />'
    $xml=$xml.Replace('</application>',"$metadata</application>")
}
if($DebugWebView){$xml=$xml.Replace('android:debuggable="false"','android:debuggable="true"')}
[IO.File]::WriteAllText($manifest,$xml,(New-Object Text.UTF8Encoding $false))
$sources=@(Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot 'src') -Recurse -Filter '*.java' | ForEach-Object FullName)
Invoke-Build $javac (@('--release','8','-classpath',$AndroidJar,'-d',$classes)+$sources)
$classFiles=@(Get-ChildItem -LiteralPath $classes -Recurse -Filter '*.class' | ForEach-Object FullName)
Invoke-Build $java (@('-cp',(Join-Path $BuildTools 'lib\d8.jar'),'com.android.tools.r8.D8','--lib',$AndroidJar,'--min-api','26','--output',$dex)+$classFiles)
$resources=Join-Path $OutputDirectory 'resources.zip'
Invoke-Build (Join-Path $BuildTools 'aapt2.exe') @('compile','--dir',(Join-Path $PSScriptRoot 'res'),'-o',$resources)
$unsigned=Join-Path $OutputDirectory 'unsigned.apk'
Invoke-Build (Join-Path $BuildTools 'aapt2.exe') @('link','-I',$AndroidJar,'--manifest',$manifest,'-A',(Join-Path $PSScriptRoot 'assets'),'-o',$unsigned,$resources)
Invoke-Build $jar @('uf',$unsigned,'-C',$dex,'classes.dex')
$aligned=Join-Path $OutputDirectory 'aligned.apk'
Invoke-Build (Join-Path $BuildTools 'zipalign.exe') @('-f','4',$unsigned,$aligned)
$apk=Join-Path $OutputDirectory 'ArcadeCompanion.apk'
Invoke-Build $java @('-jar',(Join-Path $BuildTools 'lib\apksigner.jar'),'sign','--ks',$KeyStore,'--ks-key-alias',$KeyAlias,'--ks-pass',('file:'+$PasswordFile),'--out',$apk,$aligned)
Invoke-Build $java @('-jar',(Join-Path $BuildTools 'lib\apksigner.jar'),'verify','--verbose',$apk)
Get-FileHash -LiteralPath $apk -Algorithm SHA256
