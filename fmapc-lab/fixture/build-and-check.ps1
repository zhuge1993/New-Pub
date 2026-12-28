# Intended only for an authorized isolated Windows test runner, not the everyday host.
# Requires MSVC developer environment. Builds and executes only this known fixture.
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
    $result = @(& ".\fixture.exe")
    if ($LASTEXITCODE -ne 0 -or $result.Count -ne 2 -or $result[0] -cne "FMAPC_FIXTURE_EXE_OK:42" -or $result[1] -cne "FMAPC_FIXTURE_PLUGIN_OK:42") {
      throw "Known-answer fixture output did not match."
    }
    $evidence = [ordered]@{
        scope = "native Windows EXE and known-answer DLL smoke only"
        exe_sha256 = (Get-FileHash -LiteralPath ".\fixture.exe" -Algorithm SHA256).Hash.ToLower()
        dll_sha256 = (Get-FileHash -LiteralPath ".\fixture_plugin.dll" -Algorithm SHA256).Hash.ToLower()
        output = $result
        exe_exit_code = 0
        desktop_acceptance = $false
        virtualization_verified = $false
        reset_verified = $false
    }
    $evidence | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath ".\evidence.json" -Encoding UTF8
    $evidence | ConvertTo-Json -Depth 3
}
finally { Pop-Location }
