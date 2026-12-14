# Optional Windows launchers. Preserve existing preferences and memory cards.
[CmdletBinding()]
param([string]$Destination = (Split-Path -Parent $PSScriptRoot))
$ErrorActionPreference = 'Stop'
$pcDir = Join-Path (Split-Path -Parent $PSScriptRoot) 'PC'
$exe = Join-Path $pcDir 'Crash Twinsanity.exe'
if (!(Test-Path -LiteralPath $exe -PathType Leaf)) { throw "Jogo ausente em $exe" }
$dest = (Get-Item -LiteralPath $Destination).FullName
if (!(Test-Path -LiteralPath $dest -PathType Container)) { throw 'A pasta de atalhos precisa existir.' }
$userdata = Join-Path $pcDir 'userdata'
[IO.Directory]::CreateDirectory($userdata) | Out-Null
$low = Join-Path $userdata 'leve.ini'
if (!(Test-Path -LiteralPath $low)) {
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
if (!(Test-Path -LiteralPath $localized)) {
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
if (!(Test-Path -LiteralPath $remaster)) {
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
$profiles = @(
    @{ Name = 'Remaster HD'; Description = 'PT-BR, tela cheia 16:9, renderização 4x e FPS automáticos'; Options = '--config userdata/remaster.ini' }
    @{ Name = 'Jogar em PT-BR'; Description = 'Menus em português e áudio original'; Options = '--config userdata/bilingue.ini' }
    @{ Name = 'Modo leve'; Description = 'Perfil separado em português com escala 1x e FPS automáticos'; Options = '--config userdata/leve.ini' }
)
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
