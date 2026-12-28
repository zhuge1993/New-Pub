# Known-answer fixture only. Intended for the authorized isolated Windows test runner.
param([Parameter(Mandatory=$true)][string]$OutputDirectory)
$ErrorActionPreference = "Stop"
if (Test-Path -LiteralPath $OutputDirectory) { throw "Choose a new output directory." }
$src = $PSScriptRoot
New-Item -ItemType Directory -Path $OutputDirectory | Out-Null
Push-Location -LiteralPath $OutputDirectory
try {
    & cl.exe /nologo /W4 /WX /LD (Join-Path $src "fixture_plugin.c") /link /OUT:fixture_plugin.dll /IMPLIB:fixture_plugin.lib
    if ($LASTEXITCODE -ne 0) { throw "Fixture DLL build failed." }
    & cl.exe /nologo /W4 /WX (Join-Path $src "fixture.c") fixture_plugin.lib /link /OUT:fixture.exe
    if ($LASTEXITCODE -ne 0) { throw "Fixture EXE build failed." }
    $names = @("fixture.exe", "fixture_plugin.dll")
    $base = (Get-Location).Path
    $hash = @{}
    foreach ($name in $names) {
        $hash[$name] = (Get-FileHash -LiteralPath (Join-Path $base $name) -Algorithm SHA256).Hash.ToLower()
    }
    $runs = @()
    foreach ($id in @("case-a","case-b")) {
        $dir = Join-Path $base $id
        New-Item -ItemType Directory -Path $dir | Out-Null
        foreach ($name in $names) {
            $dest = Join-Path $dir $name
            Copy-Item -LiteralPath (Join-Path $base $name) -Destination $dest
            if ((Get-FileHash -LiteralPath $dest -Algorithm SHA256).Hash.ToLower() -cne $hash[$name]) { throw "Staged copy mismatch." }
        }
        Push-Location -LiteralPath $dir
        try {
            $result = @(& ".\fixture.exe")
            if ($LASTEXITCODE -ne 0 -or $result.Count -ne 2 -or $result[0] -cne "FMAPC_FIXTURE_EXE_OK:42" -or $result[1] -cne "FMAPC_FIXTURE_PLUGIN_OK:42") {
                throw "Known-answer fixture output did not match."
            }
            $runs += [ordered]@{case_id = $id; output = $result; exit_code = 0}
        }
        finally { Pop-Location }
    }
    $caseA = Join-Path $base "case-a"
    $caseB = Join-Path $base "case-b"
    $marker = Join-Path $caseA "synthetic-marker.txt"
    Set-Content -LiteralPath $marker -Value "case-a-only"
    if ((Test-Path -LiteralPath (Join-Path $caseB "synthetic-marker.txt")) -or (Test-Path -LiteralPath (Join-Path $base "synthetic-marker.txt"))) { throw "Unexpected marker outside the intended directory." }
    # Remove only files created inside this fresh, named fixture directory.
    foreach ($name in $names) { Remove-Item -LiteralPath (Join-Path $caseA $name) }
    Remove-Item -LiteralPath $marker
    Remove-Item -LiteralPath $caseA
    if ((Test-Path -LiteralPath $caseA) -or -not (Test-Path -LiteralPath $caseB)) { throw "Fixture cleanup check failed." }
    foreach ($name in $names) {
        foreach ($dir in @($base,$caseB)) {
            if ((Get-FileHash -LiteralPath (Join-Path $dir $name) -Algorithm SHA256).Hash.ToLower() -cne $hash[$name]) { throw "Remaining file changed." }
        }
    }
    $evidence = [ordered]@{
        scope = "native Windows EXE, known-answer DLL, and ordinary staged-directory smoke only"
        exe_sha256 = $hash["fixture.exe"]
        dll_sha256 = $hash["fixture_plugin.dll"]
        cases = $runs
        staged_copy_integrity_verified = $true
        marker_separation_verified = $true
        workspace_cleanup_verified = $true
        desktop_acceptance = $false
        virtualization_verified = $false
        vm_shared_folder_verified = $false
        reset_verified = $false
    }
    $evidence | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath ".\evidence.json" -Encoding UTF8
    $evidence | ConvertTo-Json -Depth 5
}
finally { Pop-Location }
