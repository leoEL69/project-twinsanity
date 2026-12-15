# Exercise the renderer's PPM writer on partial blocks, flipped rows and wide frames.
[CmdletBinding()]
param([string]$Out = 'analysis\ppm-tests')
$ErrorActionPreference = 'Stop'
$base = Split-Path -Parent $PSScriptRoot
$src = Join-Path $base 'native\engine\engine\platform\ps2e\ps2e_draw.cpp'
$functionBody = [regex]::Match([IO.File]::ReadAllText($src), '(?ms)^static int WriteRgbRows\(.+?^\}')
if (!$functionBody.Success) { throw 'WriteRgbRows ausente.' }
$vs = 'C:\Program Files\Microsoft Visual Studio\2022\Community'
& "$vs\Common7\Tools\Launch-VsDevShell.ps1" -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
$dest = [IO.Directory]::CreateDirectory((Join-Path $base $Out)).FullName
Push-Location -LiteralPath $dest
try {
    Set-Content -LiteralPath 'write_rgb.inc' -Value $functionBody.Value -Encoding utf8
    & "$base\native\build-tools\llvm\bin\clang-cl.exe" /nologo /std:c++17 /EHsc /O2 /MD /D_CRT_SECURE_NO_WARNINGS "/I$dest" "$base\tools\test_ppm_rows.cpp" /Fe:test_ppm_rows.exe
    if ($LASTEXITCODE -ne 0) { throw 'Compilation failed' }
    & "$dest\test_ppm_rows.exe"
    if ($LASTEXITCODE -ne 0) { throw "PPM failed ($LASTEXITCODE)" }
} finally { Pop-Location }
