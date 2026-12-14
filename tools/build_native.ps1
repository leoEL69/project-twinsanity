param([string]$Target = "twinsanityevolved", [int]$Jobs = 8, [switch]$Rust, [switch]$Portable, [string]$Iso = $env:TWINSANITY_ISO)
$ErrorActionPreference = 'Stop'
function Get-NativeFileDigest([string]$Path) {
    $sha = [Security.Cryptography.SHA256]::Create()
    $inputFile = [IO.File]::OpenRead($Path)
    try { return [BitConverter]::ToString($sha.ComputeHash($inputFile)) }
    finally { $inputFile.Dispose(); $sha.Dispose() }
}
$base = Split-Path -Parent $PSScriptRoot
$src = Join-Path $base 'native'
$build = Join-Path $src 'build-pc'
$vs = 'C:\Program Files\Microsoft Visual Studio\2022\Community'
$env:PYTHONUTF8='1'
$env:CMAKE_BUILD_PARALLEL_LEVEL="$Jobs"
& "$vs\Common7\Tools\Launch-VsDevShell.ps1" -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
$env:Path="$src\build-tools\llvm\bin;$vs\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin;$vs\Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja;$env:Path"
# Reutilize os objetos do motor e defina o modo explicitamente a cada configuração.
$rustMode = if ($Rust) { 'ON' } else { 'OFF' }
if ($Rust) {
    $cache = Join-Path $build 'CMakeCache.txt'
    $library = Join-Path $build 'tegame.lib'
    $baseline = Join-Path $build 'tegame-c.lib'
    if ((Test-Path -LiteralPath $library) -and (Test-Path -LiteralPath $cache) -and
        !(Test-Path -LiteralPath $baseline) -and
        !(Select-String -LiteralPath $cache -Pattern '^TE_RUST:BOOL=(ON|1|TRUE|YES)$' -Quiet)) {
        Copy-Item -LiteralPath $library -Destination $baseline
    }
}
$portableMode = if ($Rust -and $Portable) { 'ON' } else { 'OFF' }
$languageDir = ''
if ($Portable -and $Rust -and $Iso) {
    $langBase = Join-Path $build 'language'
    $languageDir = Join-Path $langBase 'portuguese'
    python -B "$PSScriptRoot\ptbr_menu.py" --iso $Iso --out $langBase --refresh-build
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao preparar os menus PT-BR.' }
    $languageDir = $languageDir.Replace('\','/')
}
cmake -S $src -B $build -G Ninja "-DTE_PTBR_DIR:PATH=$languageDir" "-DTE_RUST:BOOL=$rustMode" "-DTE_LOCAL_PACKAGE:BOOL=$portableMode" -DCMAKE_BUILD_TYPE=Release "-DCMAKE_TOOLCHAIN_FILE=$src\cmake\rust-local.cmake"
if($LASTEXITCODE -ne 0){throw 'Erro na configuração do CMake'}
cmake --build $build --parallel $Jobs --target $Target
if($LASTEXITCODE -ne 0){throw 'Erro na compilação'}
if ($Target -eq 'twinsanityevolved') {
    $dlls = Get-ChildItem -Path "$src\build-tools\SDL2-2.32.10\lib\x64\SDL2.dll","$src\build-tools\ffmpeg-n8.1-latest-win64-lgpl-shared-8.1\bin\*.dll"
    foreach ($dll in $dlls) {
        $dest = Join-Path $build $dll.Name
        if (!(Test-Path -LiteralPath $dest) -or ((Get-NativeFileDigest $dest) -ne (Get-NativeFileDigest $dll.FullName))) {
            Copy-Item -LiteralPath $dll.FullName -Destination $build
        }
    }
}
