[CmdletBinding()]
param([string]$Out = 'analysis\rc19\mesh')
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (![IO.Path]::IsPathRooted($Out)) { $Out = Join-Path $root $Out }
$build = [IO.Directory]::CreateDirectory([IO.Path]::GetFullPath($Out)).FullName
$cc = "$root/native/build-tools/llvm/bin/clang-cl.exe"
$gfx = "$root/native/engine/games/slus_20909_crash_twinsanity/hle/graphics"
$lib = "$root/native/build-pc/engine/engine/platform"
$previous = $env:TE_GFX_MESH_SIMD
Push-Location -LiteralPath $build
try {
    if (!(Select-String -LiteralPath "$gfx/mesh_geometry.cpp" -SimpleMatch 'TE_GFX_MESH_SIMD' -Quiet)) {
        throw 'MeshGeometry does not implement TE_GFX_MESH_SIMD in this checkout'
    }
    & $cc /nologo -TP -DNOMINMAX -DPS2R_SIMD_DISPATCH=1 -DWIN32_LEAN_AND_MEAN -D_CRT_NONSTDC_NO_WARNINGS -D_CRT_SECURE_NO_WARNINGS -D_USE_MATH_DEFINES `
        "-I$root/native/engine" /DWIN32 /D_WINDOWS /EHsc /O2 /Ob2 /DNDEBUG /std:c++17 -MD /clang:-Wall -Wextra -Werror /clang:-ffp-contract=off `
        /Fetest_pc_mesh.exe "$PSScriptRoot/test_pc_mesh.cpp" "$gfx/mesh_geometry.cpp" "$gfx/rounding_guard.cpp" `
        /link "$lib/../gs/hle/ir/ps2r_gs_ir.lib" "$lib/ps2r_platform.lib" "$lib/ps2r_host.lib" dbghelp.lib psapi.lib winmm.lib
    if ($LASTEXITCODE -ne 0) { throw 'Mesh test compile failed' }
    # BuildPrepared caches the mode. Generate a fresh reference and run each mode in its own process.
    $failed = @()
    foreach ($mode in 0, 1, 2) {
        $env:TE_GFX_MESH_SIMD = [string]$mode
        & ./test_pc_mesh.exe | Tee-Object -FilePath "report_$mode.txt"
        if ($LASTEXITCODE -ne 0) {
            if (!$mode) { throw 'Scalar reference failed' }
            $failed += $mode
        }
    }
    if ($failed.Count) { throw "Mesh differential failed for TE_GFX_MESH_SIMD=$($failed -join ',')" }
} finally {
    $env:TE_GFX_MESH_SIMD = $previous
    Pop-Location
}
