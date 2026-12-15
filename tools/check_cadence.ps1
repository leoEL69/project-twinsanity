[CmdletBinding()]
param([string]$Out = "analysis\cadence-tests")
$ErrorActionPreference = "Stop"
$base = Split-Path -Parent $PSScriptRoot
$vs = 'C:\Program Files\Microsoft Visual Studio\2022\Community'
& "$vs\Common7\Tools\Launch-VsDevShell.ps1" -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
$build = [IO.Path]::GetFullPath((Join-Path $base $Out))
[IO.Directory]::CreateDirectory($build) | Out-Null
$eng = Join-Path $base 'native\engine'
$src = Join-Path $base 'native\platform\nativeee\host'
$hostLib = Join-Path $base 'native\build-pc\engine\engine\platform\ps2r_host.lib'
Push-Location -LiteralPath $build
try {
    & "$base\native\build-tools\llvm\bin\clang-cl.exe" /nologo /std:c++17 /EHsc /O2 /MD "/I$eng" "/I$src" "$base\tools\check_cadence.cpp" "$eng\engine\platform\ps2e\present_pacer.cpp" $hostLib winmm.lib dbghelp.lib psapi.lib /Fe:cadence.exe
    if ($LASTEXITCODE -ne 0) { throw "Compilation failed" }
    & "$build\cadence.exe"
    if ($LASTEXITCODE -ne 0) { throw "Cadence tests failed" }
    & "$base\native\build-tools\llvm\bin\clang-cl.exe" /nologo /std:c++17 /EHsc /O2 /MD "/I$eng" "$base\tools\check_play_priority.cpp" $hostLib winmm.lib dbghelp.lib psapi.lib /Fe:play_priority.exe
    if ($LASTEXITCODE -ne 0) { throw "Play priority compilation failed" }
    & "$build\play_priority.exe"
    if ($LASTEXITCODE -ne 0) { throw "Play priority tests failed" }
    & "$base\native\build-tools\llvm\bin\clang-cl.exe" /nologo /std:c++17 /EHsc /O2 /MD "/I$eng" "$base\tools\check_reprojection.cpp" "$eng\engine\platform\ps2e\scene_interpolator.cpp" /Fe:reproject.exe
    if ($LASTEXITCODE -ne 0) { throw "Interpolation compilation failed" }
    & "$build\reproject.exe"
    if ($LASTEXITCODE -ne 0) { throw "Interpolation tests failed" }
} finally { Pop-Location }
