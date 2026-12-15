[CmdletBinding()]
param([string]$Out = 'analysis\rc24\ppm-async')
$ErrorActionPreference = 'Stop'
$base = Split-Path -Parent $PSScriptRoot
$src = [IO.File]::ReadAllText((Join-Path $base 'native\engine\engine\platform\ps2e\ps2e_draw.cpp'))
$pieces = foreach ($name in 'MainPpmWriter','ps2e_draw_bind_thread','WriteRgbRows','ps2e_draw_write_ppm') {
    $match = [regex]::Match($src, "(?ms)^(?:static |int )[^\r\n]*?\b$name\(.+?^\}")
    if (!$match.Success) { throw "Missing $name" }
    $match.Value
}
$vs = 'C:\Program Files\Microsoft Visual Studio\2022\Community'
& "$vs\Common7\Tools\Launch-VsDevShell.ps1" -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
$dest = [IO.Directory]::CreateDirectory((Join-Path $base $Out)).FullName
Push-Location -LiteralPath $dest
try {
    Set-Content -LiteralPath 'capture.inc' -Value $pieces -Encoding utf8
    & "$base\native\build-tools\llvm\bin\clang-cl.exe" /nologo /std:c++17 /EHsc /O2 /MD /D_CRT_SECURE_NO_WARNINGS /clang:-Wall -Wextra -Werror "/I$dest" "/I$base\native\engine" "$base\tools\test_ppm_async.cpp" /Fe:test_ppm_async.exe
    if ($LASTEXITCODE -ne 0) { throw 'Compilation failed' }
    Write-Host 'Two simulated write failures are expected.'
    foreach ($mode in 'main','renderer') {
        $run = [IO.Directory]::CreateDirectory((Join-Path $dest ([guid]::NewGuid().ToString('N')))).FullName
        [void][IO.Directory]::CreateDirectory((Join-Path $run 'frames'))
        Push-Location -LiteralPath $run
        try {
            if ($mode -eq 'main') { & "$dest\test_ppm_async.exe" }
            else { & "$dest\test_ppm_async.exe" renderer }
            if ($LASTEXITCODE -ne 0) { throw "PPM async failed ($mode, $LASTEXITCODE)" }
            & "$dest\test_ppm_async.exe" verify
            if ($LASTEXITCODE -ne 0) { throw "PPM exit drain failed ($mode, $LASTEXITCODE)" }
        } finally { Pop-Location }
    }
    Write-Host 'PPM async OK'
} finally { Pop-Location }
