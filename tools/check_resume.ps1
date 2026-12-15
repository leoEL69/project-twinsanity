[CmdletBinding()]
param(
    [string]$Out = 'analysis\rc24\resume',
    # Zero inherits the available CPUs. An explicit mask can only narrow it.
    [long]$Affinity = 0
)
$ErrorActionPreference = 'Stop'
$base = Split-Path -Parent $PSScriptRoot
if (![IO.Path]::IsPathRooted($Out)) { $Out = Join-Path $base $Out }
$engine = Join-Path $base 'native\engine'
$libs = Join-Path $base 'native\build-pc\engine\engine'
$shell = [System.Diagnostics.Process]::GetCurrentProcess()
$oldAffinity = $shell.ProcessorAffinity
$oldPriority = $shell.PriorityClass
if ($Affinity -ne 0 -and ($Affinity -band $oldAffinity.ToInt64()) -ne $Affinity) {
    throw ('Affinity 0x{0:X} requires unavailable CPUs. Available mask is 0x{1:X}. Omit -Affinity to inherit it.' -f $Affinity, $oldAffinity.ToInt64())
}
if (!$env:INCLUDE -or !$env:LIB) {
    $vs = 'C:\Program Files\Microsoft Visual Studio\2022\Community'
    & "$vs\Common7\Tools\Launch-VsDevShell.ps1" -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}
$build = [IO.Directory]::CreateDirectory([IO.Path]::GetFullPath($Out)).FullName
Push-Location -LiteralPath $build
try {
    if ($Affinity -ne 0) { $shell.ProcessorAffinity = [IntPtr]$Affinity }
    $shell.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::BelowNormal
    $shell.Refresh()
    'PowerShell affinity 0x{0:X}, priority {1}' -f $shell.ProcessorAffinity.ToInt64(), $shell.PriorityClass
    # Compile the current source directly. The EE archive supplies the
    # existing TickSync, TickSource and BoundaryProtocol implementations.
    & "$base\native\build-tools\llvm\bin\clang-cl.exe" /nologo /std:c++17 /EHsc /O2 /MD /DNOMINMAX `
        "/I$engine" "$base\tools\check_resume.cpp" "$engine\engine\ee\timing\field_pacer.cpp" `
        "$libs\ee\ps2r_ee.lib" "$libs\platform\ps2r_host.lib" "$libs\platform\ps2r_platform.lib" `
        winmm.lib dbghelp.lib psapi.lib /Fe:resume.exe
    if ($LASTEXITCODE -ne 0) { throw 'FieldPacer test compilation failed' }
    $report = @(& "$build\resume.exe")
    # Windows PowerShell 5.1 defaults to UTF-16 for Tee-Object. The release
    # verifier reads a plain ASCII-compatible report on both PS 5 and PS 7.
    [IO.File]::WriteAllLines((Join-Path $build 'report.txt'), [string[]]$report, [Text.UTF8Encoding]::new($false))
    $report
    if ($LASTEXITCODE -ne 0) { throw 'FieldPacer resume test failed' }
} finally {
    $shell.PriorityClass = $oldPriority
    if ($Affinity -ne 0) { $shell.ProcessorAffinity = $oldAffinity }
    Pop-Location
}
