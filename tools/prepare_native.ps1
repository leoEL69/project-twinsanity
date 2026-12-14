# Prepare sources and the icon for a fresh Windows checkout.
# Example: .\tools\prepare_native.ps1 -Iso 'D:\Games\Crash Twinsanity (USA).iso'
# Native dependencies are installed separately by native_deps.py and fetch_toolchain.ps1.
[CmdletBinding()]
param(
    [string]$Iso = $env:TWINSANITY_ISO,
    [switch]$CheckOnly
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$root = (Resolve-Path -LiteralPath (Split-Path -Parent $PSScriptRoot)).ProviderPath
$native = Join-Path $root 'native'
$upstream = 'https://github.com/menaman123/TwinsanityEvolved.git'
$commit = 'fd6840f6d143b9b15036d552f26da3e767810d3f'
$patch = Join-Path $root 'patches\native\port.patch'
$iconCode = Join-Path $root 'tools\ps2_icon.rs'
$iconHash = '811AB54F913BF6914B59C621882B772BC2E1502DD32292714014853208726ADE'

function Assert-NativeDestinationFree {
    if ((Test-Path -LiteralPath $native) -or (Get-Item -LiteralPath $native -Force -ErrorAction SilentlyContinue)) {
        throw "Refusing to change the existing path $native. Use a fresh project directory."
    }
}

function Assert-NativeDirectory([string]$Path) {
    $item = Get-Item -LiteralPath $Path -Force
    if (!$item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        (Resolve-Path -LiteralPath $Path).ProviderPath -ne $Path) {
        throw "Unexpected directory: $Path"
    }
}

Assert-NativeDirectory $root
Assert-NativeDestinationFree
if (!$Iso) { throw 'Specify -Iso or set TWINSANITY_ISO to the USA 2.00 disc image.' }
$disc = (Resolve-Path -LiteralPath $Iso).ProviderPath
if (!(Test-Path -LiteralPath $disc -PathType Leaf) -or (Get-Item -LiteralPath $disc).Length -ne 2108489728) {
    throw 'Expected a 2,108,489,728 byte USA 2.00 disc image.'
}
if ((Get-FileHash -LiteralPath $disc -Algorithm SHA1).Hash -ne '4F1A56F633C1B500BF3E39A0DF1FDC8F101018FF') {
    throw 'Disc mismatch. This build expects SLUS-20909 USA 2.00.'
}
foreach ($file in $patch, $iconCode, (Join-Path $root 'src\archive.rs')) {
    if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw "Required file missing: $file" }
}
if (Select-String -LiteralPath $patch -Quiet -Pattern '^(GIT binary patch|Binary files |diff --git .*\.ico$)') {
    throw 'The native patch must contain source text only.'
}
$git = (Get-Command git.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
$rustc = (Get-Command rustc.exe -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
if ($CheckOnly) {
    Write-Output 'Local input checks passed. No network request made. Patch applicability is checked during preparation.'
    return
}

# Use a fresh sibling directory on the same volume. Directory.Move fails if
# another process creates native while the clone or icon generation is running.
$tempName = '.native-staging-' + [guid]::NewGuid().ToString('N')
$temp = Join-Path $root $tempName
if (Test-Path -LiteralPath $temp) { throw "Temporary path occupied: $temp" }
[IO.Directory]::CreateDirectory($temp) | Out-Null
Assert-NativeDirectory $temp
$checkout = Join-Path $temp 'checkout'
$reader = Join-Path $temp 'ps2_icon.exe'
$render = Join-Path $temp 'render'
$icon = Join-Path $render 'UkaUka.ico'
try {
    & $rustc --edition=2024 -O $iconCode -o $reader
    if ($LASTEXITCODE -ne 0) { throw 'Could not compile the local icon reader.' }
    & $reader --iso $disc --out $render
    if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $icon -Algorithm SHA256).Hash -ne $iconHash) {
        throw 'Could not reproduce the expected Windows icon from the supplied disc.'
    }

    & $git clone --quiet --no-checkout --no-tags --filter=blob:none --config core.autocrlf=false --config core.eol=lf --config core.longpaths=true $upstream $checkout
    if ($LASTEXITCODE -ne 0) { throw 'Upstream clone failed.' }
    Assert-NativeDirectory $checkout
    & $git -C $checkout checkout --quiet --detach $commit
    if ($LASTEXITCODE -ne 0) { throw 'Could not check out the pinned commit.' }
    $head = & $git -C $checkout rev-parse --verify HEAD
    if ($LASTEXITCODE -ne 0 -or $head -ne $commit) { throw 'Unexpected upstream revision.' }
    & $git -C $checkout apply --check --whitespace=nowarn $patch
    if ($LASTEXITCODE -ne 0) { throw 'Patch does not match the pinned sources.' }
    & $git -C $checkout apply --whitespace=nowarn $patch
    if ($LASTEXITCODE -ne 0) { throw 'Could not apply the native source changes.' }

    foreach ($part in 'cmake\portable.cmake', 'cmake\rust-local.cmake', 'runner\win\game.rc.in',
             'runner\win\portable.cpp', 'runner\win\avcodec.def', 'runner\win\avutil.def', 'runner\win\swscale.def',
             'rust-game\abi.py', 'rust-game\port.py', 'rust-game\prelude.rs', 'rust-game\gameplay\air.rs',
             'rust-game\gameplay\spin.rs', 'rust-game\gameplay\jump.rs') {
        if (!(Test-Path -LiteralPath (Join-Path $checkout $part) -PathType Leaf)) { throw "Incomplete patch: $part" }
    }
    Assert-NativeDirectory (Join-Path $checkout 'runner')
    Assert-NativeDirectory (Join-Path $checkout 'runner\win')
    [IO.File]::Copy($icon, (Join-Path $checkout 'runner\win\UkaUka.ico'), $false)
    Assert-NativeDirectory $root
    Assert-NativeDirectory $temp
    Assert-NativeDirectory $checkout
    Assert-NativeDestinationFree
    if ($checkout -ne [IO.Path]::Combine($root, $tempName, 'checkout') -or
        $native -ne [IO.Path]::Combine($root, 'native')) { throw 'Unexpected source or destination.' }
    [IO.Directory]::Move($checkout, $native)
    Write-Output "Prepared $native at $commit with the local source patch and icon."
} finally {
    # Remove only the local files produced by this invocation. If a checkout
    # failed, leave it in the ignored staging directory for inspection.
    Assert-NativeDirectory $temp
    if (Test-Path -LiteralPath $render) {
        Assert-NativeDirectory $render
        foreach ($name in 'UkaUka.ico','UkaUka.png','texture.png') {
            $path = Join-Path $render $name
            if (Test-Path -LiteralPath $path -PathType Leaf) { Remove-Item -LiteralPath $path }
        }
        if (!(Get-ChildItem -LiteralPath $render -Force)) { [IO.Directory]::Delete($render, $false) }
    }
    foreach ($name in 'ps2_icon.exe','ps2_icon.pdb') {
        $path = Join-Path $temp $name
        if (Test-Path -LiteralPath $path -PathType Leaf) { Remove-Item -LiteralPath $path }
    }
    if (!(Get-ChildItem -LiteralPath $temp -Force)) { [IO.Directory]::Delete($temp, $false) }
    else { Write-Warning "Temporary files retained at $temp" }
}
