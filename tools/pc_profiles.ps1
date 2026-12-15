# Optional Windows launchers. Preserve existing preferences and memory cards.
[CmdletBinding()]
param([string]$Destination, [switch]$Light60Only, [switch]$Original60Only)
$ErrorActionPreference = 'Stop'
if ($Original60Only -and $Light60Only) { throw 'Escolha um único perfil ou omita os dois parâmetros.' }
if (!$Destination) { $Destination = Split-Path -Parent $PSScriptRoot }
$pcDir = Join-Path (Split-Path -Parent $PSScriptRoot) 'PC'
$exe = Join-Path $pcDir 'Crash Twinsanity.exe'
if (!(Test-Path -LiteralPath $exe -PathType Leaf)) { throw "Jogo ausente em $exe" }
$dest = (Get-Item -LiteralPath $Destination).FullName
if (!(Test-Path -LiteralPath $dest -PathType Container)) { throw 'A pasta de atalhos precisa existir.' }
$userdata = Join-Path $pcDir 'userdata'
[IO.Directory]::CreateDirectory($userdata) | Out-Null
$low = Join-Path $userdata 'leve.ini'
if (!$Original60Only -and !(Test-Path -LiteralPath $low)) {
    $config = @(
        'game.text_language = portuguese'
        'game.speech_language = english'
        'game.slide_steering = retail'
        'video.aspect = 16:9'
        'video.fullscreen = borderless'
        'video.scale = 1'
        'video.texture_filter = bilinear'
        'video.vsync = off'
        'video.frame_rate = auto'
        'video.interp = on'
    )
    [IO.File]::WriteAllLines($low, $config, [Text.UTF8Encoding]::new($false))
}
# Opening this profile again respects later language changes in the game's menu.
$localized = Join-Path $userdata 'bilingue.ini'
if (!$Light60Only -and !$Original60Only -and !(Test-Path -LiteralPath $localized)) {
    $config = @(
        'game.text_language = portuguese'
        'game.speech_language = english'
        'game.slide_steering = retail'
        'video.frame_rate = auto'
        'video.interp = on'
    )
    [IO.File]::WriteAllLines($localized, $config, [Text.UTF8Encoding]::new($false))
}
$remaster = Join-Path $userdata 'remaster.ini'
if (!$Light60Only -and !$Original60Only -and !(Test-Path -LiteralPath $remaster)) {
    $config = @(
        'game.text_language = portuguese'
        'game.speech_language = english'
        'game.slide_steering = retail'
        'video.aspect = 16:9'
        'video.fullscreen = borderless'
        'video.fit_mode = fit'
        'video.scale = 4'
        'video.texture_filter = bilinear'
        'video.vsync = off'
        'video.frame_rate = auto'
        'video.interp = on'
    )
    [IO.File]::WriteAllLines($remaster, $config, [Text.UTF8Encoding]::new($false))
}
$originalPath = Join-Path $userdata 'original60.ini'
if (!$Light60Only -and !(Test-Path -LiteralPath $originalPath)) {
    $config = @(
        'game.text_language = portuguese'
        'game.speech_language = english'
        'game.slide_steering = retail'
        'video.aspect = 4:3'
        'video.fullscreen = borderless'
        'video.scale = 1'
        'video.texture_filter = title'
        'video.texture_scale = 1x'
        'video.vsync = off'
        'video.frame_rate = auto'
        'video.interp = on'
    )
    # Keep camera and button preferences on first use. Later changes to
    # the two profiles are independent. Never inherit graphics overrides.
    $main = Join-Path $userdata 'ps2r.ini'
    if (Test-Path -LiteralPath $main -PathType Leaf) {
        $config += @([IO.File]::ReadAllLines($main) | Where-Object { $_ -match '^\s*game\.(camera_(?:invert_[xy]|speed_[xy]|precision)|pad_map|key_map|mouse_speed)\s*=' })
    }
    [IO.File]::WriteAllLines($originalPath, $config, [Text.UTF8Encoding]::new($false))
}
$original60 = @{ Name = 'Original 60 FPS'; Description = 'PT-BR, 4:3, filtro e texturas originais, limite de 60 FPS'; Options = '--config userdata/original60.ini --frame-rate 60' }
$light60 = @{ Name = 'Modo leve 60 FPS'; Description = 'PT-BR, escala 1x e limite de 60 FPS'; Options = '--config userdata/leve.ini --frame-rate 60' }
$profiles = @(
    $original60
    $light60
    @{ Name = 'Remaster HD'; Description = 'PT-BR, tela cheia 16:9, renderização 4x e FPS automáticos'; Options = '--config userdata/remaster.ini' }
    @{ Name = 'Jogar em PT-BR'; Description = 'Menus em português e áudio original'; Options = '--config userdata/bilingue.ini' }
    @{ Name = 'Modo leve'; Description = 'Perfil separado em português com escala 1x e FPS automáticos'; Options = '--config userdata/leve.ini' }
)
if ($Light60Only) { $profiles = @($light60) }
if ($Original60Only) { $profiles = @($original60) }
$shell = New-Object -ComObject WScript.Shell
foreach ($profileInfo in $profiles) {
    $path = Join-Path $dest ($profileInfo.Name + '.lnk')
    if (Test-Path -LiteralPath $path) { Write-Output "Atalho existente preservado em $path"; continue }
    $shortcut = $shell.CreateShortcut($path)
    $shortcut.TargetPath = $exe
    $shortcut.WorkingDirectory = $pcDir
    $shortcut.Arguments = $profileInfo.Options
    $shortcut.Description = $profileInfo.Description
    $shortcut.IconLocation = "$exe,0"
    $shortcut.Save()
    $saved = $shell.CreateShortcut($path)
    if ($saved.TargetPath -ne $exe -or $saved.Arguments -ne $profileInfo.Options -or $saved.WorkingDirectory -ne $pcDir) {
        throw "Erro ao verificar o atalho $path"
    }
    Write-Output "Atalho criado em $path"
}
