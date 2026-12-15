[CmdletBinding()]
param([string]$Out = 'analysis\rc24\skin')
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (![IO.Path]::IsPathRooted($Out)) { $Out = Join-Path $root $Out }
$build = [IO.Directory]::CreateDirectory([IO.Path]::GetFullPath($Out)).FullName
$cc = "$root/native/build-tools/llvm/bin/clang-cl.exe"
$lib = "$root/native/build-pc/engine/engine/platform"
$vu1 = "$root/native/build-pc/engine/games/slus_20909_crash_twinsanity/vu1_library"
$previous = $env:TE_GFX_MESH_SIMD
Push-Location -LiteralPath $build
try {
    & $cc /nologo -TP -DNOMINMAX -DPS2R_SIMD_DISPATCH=1 -DWIN32_LEAN_AND_MEAN -D_CRT_NONSTDC_NO_WARNINGS -D_CRT_SECURE_NO_WARNINGS -D_USE_MATH_DEFINES `
        "-I$root/native/engine" /DWIN32 /D_WINDOWS /EHsc /O2 /Ob2 /Gy /DNDEBUG /std:c++17 -MD /clang:-Wall -Wextra -Werror /clang:-fno-strict-aliasing /clang:-fwrapv `
        /Fetest_pc_skin.exe "$PSScriptRoot/test_pc_skin.cpp" /link /OPT:REF "$vu1/ps2r_title_vu1_library.lib" "$lib/../vu/ps2r_vu.lib" `
        "$lib/ps2r_platform.lib" "$lib/ps2r_host.lib" dbghelp.lib psapi.lib winmm.lib
    if ($LASTEXITCODE -ne 0) { throw 'Skin test compile failed' }
    foreach ($mode in 0, 1, 2) {
        $env:TE_GFX_MESH_SIMD = [string]$mode
        & ./test_pc_skin.exe | Tee-Object -FilePath "report_$mode.txt"
        if ($LASTEXITCODE -ne 0) { throw "Skin differential failed for TE_GFX_MESH_SIMD=$mode" }
    }
} finally {
    $env:TE_GFX_MESH_SIMD = $previous
    Pop-Location
}
