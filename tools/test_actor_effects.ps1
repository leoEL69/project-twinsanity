[CmdletBinding()]
param([string]$Out = "analysis\rc21\shadows")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$build = [IO.Path]::GetFullPath((Join-Path $root $Out))
[IO.Directory]::CreateDirectory($build) | Out-Null
$cc = "$root/native/build-tools/llvm/bin/clang-cl.exe"
$hle = "$root/native/engine/games/slus_20909_crash_twinsanity/hle"
$nativeee = "$root/native/platform/nativeee"
$lib = "$root/native/build-pc/engine/engine/platform"
$previous = $env:TE_GFX_SHADOW_SIMD
Push-Location -LiteralPath $build
try {
    # Use the actual internal packing method without linking the entire game host.
    $hostSource = Get-Content -Raw -LiteralPath "$nativeee/host/math_vu0.cpp"
    $view = [regex]::Match($hostSource, '(?ms)^struct ParticleView \{.*?^\};')
    if (!$view.Success) { throw 'ParticleView declaration missing' }
    Set-Content -LiteralPath 'particle_view.inc' -Value $view.Value -Encoding utf8
    & $cc /nologo -TP -DNOMINMAX -DPS2R_SIMD_DISPATCH=1 -DWIN32_LEAN_AND_MEAN -D_CRT_NONSTDC_NO_WARNINGS -D_CRT_SECURE_NO_WARNINGS -D_USE_MATH_DEFINES `
        "-I$root/native/engine" "-I$build" /EHsc /O2 /DNDEBUG /std:c++17 -MD `
        /clang:-Wall -Wextra -Werror /clang:-ffp-contract=off /Fe:actor_effects.exe "$PSScriptRoot/test_actor_effects.cpp" `
        "$hle/graphics/effects/shadow_geometry.cpp" "$hle/graphics/rounding_guard.cpp" /link "$lib/../gs/hle/ir/ps2r_gs_ir.lib" `
        "$lib/ps2r_platform.lib" "$lib/ps2r_host.lib" dbghelp.lib psapi.lib winmm.lib
    if ($LASTEXITCODE -ne 0) { throw 'Compilation failed' }
    foreach ($mode in 0,1,2) {
        $env:TE_GFX_SHADOW_SIMD = [string]$mode
        & ./actor_effects.exe | Tee-Object -FilePath "report_$mode.txt"
        if ($LASTEXITCODE -ne 0) { throw "Actor effects test failed (mode $mode)" }
    }
    # Preserve the aggregate path consumed by existing conformance scripts.
    Copy-Item -LiteralPath 'report_2.txt' -Destination 'report.txt' -Force
} finally {
    $env:TE_GFX_SHADOW_SIMD = $previous
    Pop-Location
}
