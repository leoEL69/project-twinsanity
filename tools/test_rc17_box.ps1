[CmdletBinding()]
param([string]$Out = "analysis\rc18\cpu")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$build = [IO.Path]::GetFullPath((Join-Path $root $Out))
[IO.Directory]::CreateDirectory($build) | Out-Null
$cc = "$root/native/build-tools/llvm/bin/clang-cl.exe"
$math = "$root/native/engine/games/slus_20909_crash_twinsanity/hle/math"
$lib = "$root/native/build-pc/engine/engine/platform"
$previous = $env:TE_CULLING_SSE2
Push-Location -LiteralPath $build
try {
    foreach ($simd in 0, 1) {
        $binary = "test_box_$simd.exe"
        & $cc /nologo -TP -DNOMINMAX "-DPS2R_SIMD_DISPATCH=$simd" -DWIN32_LEAN_AND_MEAN -D_CRT_NONSTDC_NO_WARNINGS -D_CRT_SECURE_NO_WARNINGS -D_USE_MATH_DEFINES `
            "-I$root/native/engine" /DWIN32 /D_WINDOWS /EHsc /O2 /Ob2 /DNDEBUG /std:c++17 -MD /clang:-Wall -Wextra -Werror /clang:-ffp-contract=off `
            "/Fe$binary" "$PSScriptRoot/test_rc17_box.cpp" "$math/culling_math.cpp" /link "$lib/ps2r_platform.lib" "$lib/ps2r_host.lib" dbghelp.lib psapi.lib winmm.lib
        if ($LASTEXITCODE -ne 0) { throw 'Compile failed' }
        $env:TE_CULLING_SSE2 = '0'
        & "./$binary" | Tee-Object -FilePath "report_$simd.txt"
        if ($LASTEXITCODE -ne 0) { throw 'Differential failed' }
        if ($simd) {
            $env:TE_CULLING_SSE2 = '1'
            & "./$binary" | Tee-Object -FilePath "report_sse2.txt"
            if ($LASTEXITCODE -ne 0) { throw 'SSE2 differential failed' }
        }
    }
} finally {
    $env:TE_CULLING_SSE2 = $previous
    Pop-Location
}
