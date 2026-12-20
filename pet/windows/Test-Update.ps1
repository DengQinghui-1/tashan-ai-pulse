# An isolated next-version executable records the launch argument instead of starting the real desktop pet.
param([Parameter(Mandatory=$true)][string]$BuiltExe)
$ErrorActionPreference = "Stop"
$case = Join-Path ([IO.Path]::GetTempPath()) ("TashanUpdate-" + [Guid]::NewGuid().ToString("N"))
[void][IO.Directory]::CreateDirectory($case)
[void][IO.Directory]::CreateDirectory((Join-Path $case 'fixture'))
$target = Join-Path $case 'TashanPet.exe'
$fixture = Join-Path $case 'fixture\TashanPet.exe'
Copy-Item -LiteralPath $BuiltExe -Destination $target
$original = (Get-FileHash -LiteralPath $target).Hash
$env:TASHAN_UPDATE_TEST = $target
$env:TASHAN_NEXT_TEST = $fixture
$env:TASHAN_MARKER_TEST = Join-Path $case 'receipt.txt'
$script = {
    $ErrorActionPreference = "Stop"
    $asm = [Reflection.Assembly]::LoadFrom($env:TASHAN_UPDATE_TEST)
    $update = $asm.GetType("TashanStone.Update")
    $ver = $asm.GetName().Version
    $next = [Version]::new($ver.Major, $ver.Minor, $ver.Build+1)
    $code = '[assembly:System.Reflection.AssemblyVersion("'+$next.ToString()+'.0")] public class TestPet {public static void Main(string[] args){System.IO.File.WriteAllText(System.Environment.GetEnvironmentVariable("TASHAN_MARKER_TEST"),string.Join(" ",args));}}'
    Add-Type -TypeDefinition $code -OutputAssembly $env:TASHAN_NEXT_TEST -OutputType WindowsApplication
    $payload = [IO.File]::ReadAllBytes($env:TASHAN_NEXT_TEST)
    $hash = (Get-FileHash -LiteralPath $env:TASHAN_NEXT_TEST -Algorithm SHA256).Hash
    $flags = [Reflection.BindingFlags]'NonPublic,Static'
    $match = $update.GetMethod("Matches",$flags)
    if (!$match.Invoke($null,@($payload,"$hash  TashanPet.exe"))) {throw "SHA-256 failed"}
    if ($match.Invoke($null,@($payload,("0"*64+"  TashanPet.exe")))) {throw "Digest mismatch went unnoticed"}
    $update.GetMethod("Install",$flags).Invoke($null,@($payload,$next))
}
try {
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($script.ToString()))
    & "$env:WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -EncodedCommand $encoded
    if ($LASTEXITCODE) {throw 'Test update failed'}
    foreach ($attempt in 1..40) {
        if (Test-Path -LiteralPath $env:TASHAN_MARKER_TEST) {break}
        Start-Sleep -Milliseconds 100
    }
    if ([IO.File]::ReadAllText($env:TASHAN_MARKER_TEST) -ne '--after-update') {throw 'Relaunch failed'}
    if ((Get-FileHash -LiteralPath $target).Hash -ne (Get-FileHash -LiteralPath $fixture).Hash) {throw 'Install mismatch'}
    $backups = @(Get-ChildItem -LiteralPath $case -Filter '*.bak')
    if ($backups.Count -ne 1 -or (Get-FileHash -LiteralPath $backups[0].FullName).Hash -ne $original) {throw 'Backup mismatch'}
    Write-Output 'PASS isolated Windows version upgrade, hash check, process launch and backup'
} finally {
    foreach ($name in 'TASHAN_UPDATE_TEST','TASHAN_NEXT_TEST','TASHAN_MARKER_TEST') {
        [Environment]::SetEnvironmentVariable($name,$null,'Process')
    }
    if ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($case)) -eq [IO.Path]::GetTempPath().TrimEnd('\') -and
        [IO.Path]::GetFileName($case) -match '^TashanUpdate-[0-9a-f]{32}$') {
        Remove-Item -LiteralPath $case -Recurse -Force
    }
}
