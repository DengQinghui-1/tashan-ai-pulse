# An isolated next-version executable records the launch argument instead of starting the real desktop pet.
param([Parameter(Mandatory=$true)][string]$BuiltExe)
$ErrorActionPreference = "Stop"
$case = Join-Path ([IO.Path]::GetTempPath()) ("TashanUpdate-" + [Guid]::NewGuid().ToString("N"))
[void][IO.Directory]::CreateDirectory($case)
[void][IO.Directory]::CreateDirectory((Join-Path $case 'fixture'))
$fixture = Join-Path $case 'fixture\TashanPet.exe'
$original = (Get-FileHash -LiteralPath $BuiltExe).Hash
$env:TASHAN_NEXT_TEST = $fixture
$script = {
    $ErrorActionPreference = "Stop"
    $ProgressPreference = "SilentlyContinue"
    $asm = [Reflection.Assembly]::LoadFrom($env:TASHAN_UPDATE_TEST)
    $update = $asm.GetType("TashanStone.Update")
    $ver = $asm.GetName().Version
    $next = [Version]::new($ver.Major, $ver.Minor, $ver.Build+1)
    # Publish the receipt only when its contents are complete and the file handle is closed.
    $code = @"
using System;
using System.IO;
[assembly:System.Reflection.AssemblyVersion("$next.0")]
public class TestPet {
    public static void Main(string[] args) {
        var receipt = Environment.GetEnvironmentVariable("TASHAN_MARKER_TEST");
        File.WriteAllText(receipt + ".tmp", string.Join(" ", args));
        File.Move(receipt + ".tmp", receipt);
    }
}
"@
    if (!(Test-Path -LiteralPath $env:TASHAN_NEXT_TEST)) {
        Add-Type -TypeDefinition $code -OutputAssembly $env:TASHAN_NEXT_TEST -OutputType WindowsApplication
    }
    $payload = [IO.File]::ReadAllBytes($env:TASHAN_NEXT_TEST)
    $hash = (Get-FileHash -LiteralPath $env:TASHAN_NEXT_TEST -Algorithm SHA256).Hash
    $flags = [Reflection.BindingFlags]'NonPublic,Static'
    $name = [IO.Path]::GetFileName($env:TASHAN_UPDATE_TEST)
    $fetch = [Func[string,int,byte[]]]{
        param($url,$limit)
        if ($url.EndsWith('/SHA256SUMS.txt')) { return ,([Text.Encoding]::UTF8.GetBytes("$hash  $name")) }
        if (!$url.EndsWith("/$name")) { throw 'Unexpected asset' }
        return ,$payload
    }
    $verified = $update.GetMethod('DownloadRelease',$flags).Invoke($null,@($next,$name,$fetch))
    $install = $update.GetMethod("Install",$flags)
    $wrongVersion = [Version]::new($next.Major,$next.Minor,$next.Build+1)
    try {
        $install.Invoke($null,@($verified,$wrongVersion))
        throw 'Accepted an assembly with the wrong version'
    } catch {
        if ($_.Exception.GetBaseException() -isnot [IO.InvalidDataException]) {throw}
    }
    if (Test-Path -LiteralPath $env:TASHAN_MARKER_TEST) {throw 'Unexpected launch'}
    $install.Invoke($null,@($verified,$next))
}
try {
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($script.ToString()))
    foreach ($name in 'TashanPet.exe','TashanStone-Windows-x64.exe') {
        $target = Join-Path $case $name
        Copy-Item -LiteralPath $BuiltExe -Destination $target
        $env:TASHAN_UPDATE_TEST = $target
        $env:TASHAN_MARKER_TEST = $target + '.receipt.txt'
        & "$env:WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -EncodedCommand $encoded
        if ($LASTEXITCODE) {throw "Test update failed for $name"}
        foreach ($attempt in 1..100) {
            if (Test-Path -LiteralPath $env:TASHAN_MARKER_TEST) {break}
            Start-Sleep -Milliseconds 100
        }
        if (!(Test-Path -LiteralPath $env:TASHAN_MARKER_TEST)) {throw "Relaunch timed out for $name"}
        if ([IO.File]::ReadAllText($env:TASHAN_MARKER_TEST) -ne '--after-update') {throw 'Relaunch failed'}
        if ((Get-FileHash -LiteralPath $target).Hash -ne (Get-FileHash -LiteralPath $fixture).Hash) {throw 'Install mismatch'}
        $backups = @(Get-ChildItem -LiteralPath $case -Filter "$name.*.bak")
        if ($backups.Count -ne 1 -or (Get-FileHash -LiteralPath $backups[0].FullName).Hash -ne $original) {throw 'Backup mismatch'}
        Write-Output "PASS $name checksum, replacement, relaunch and original backup"
    }
} finally {
    foreach ($name in 'TASHAN_UPDATE_TEST','TASHAN_NEXT_TEST','TASHAN_MARKER_TEST') {
        [Environment]::SetEnvironmentVariable($name,$null,'Process')
    }
    if ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($case)) -eq [IO.Path]::GetTempPath().TrimEnd('\') -and
        [IO.Path]::GetFileName($case) -match '^TashanUpdate-[0-9a-f]{32}$') {
        Remove-Item -LiteralPath $case -Recurse -Force
    }
}
