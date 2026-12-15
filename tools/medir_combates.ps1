#requires -Version 5.1
<#
.SYNOPSIS
    Repete até seis combates a 60 Hz sem usar configurações ou saves do jogador.
.DESCRIPTION
    Para medir com transmissão real, inicie a transmissão antes deste script.
    Cada trecho abre um novo processo visível com áudio e entradas gravadas.
    O medidor não captura a tela, não transmite e não requer Python.
    Use os estados da mesma compilação do jogo. A pasta indicada por -Dados
    deve conter mobs\ants, mobs\chase, boss\throne e boss\dingodile, ou só os
    dados dos trechos selecionados. O padrão "todos" inclui as seis cenas.
    Use -Trecho basicos para medir somente ants, chase e cortex.
    Leve usa 16:9 e filtro bilinear. Original usa 4:3 e texturas originais.
    O modo oculto usa saída 1920x1080 sem áudio. A escala interna é 1x.
    O recorte ignora os 120 primeiros quadros e os 10 últimos. O total inclui
    a abertura. O menor FPS considera janelas móveis de 60 intervalos.
    O relatório inclui modelo de CPU, núcleos, RAM visível e adaptador gráfico.
    Para comparar, faça uma rodada sem transmissão e outra com transmissão.
    Use -Base e -Transmissao com as duas pastas de resultados ou os dois
    arquivos resumo.json. A comparação apenas lê os dados. Para rodadas dos
    kits anteriores, mantenha os registros de cada trecho junto do resumo.
    -WhatIf valida os arquivos sem criar uma pasta nem abrir o jogo.
    -Saida define onde criar uma nova pasta a cada execução.
.EXAMPLE
    .\tools\medir_combates.ps1
.EXAMPLE
    .\tools\medir_combates.ps1 -Trecho chase -Oculto
.EXAMPLE
    .\tools\medir_combates.ps1 -Perfil Original -Oculto
.EXAMPLE
    .\tools\medir_combates.ps1 -Trecho basicos
.EXAMPLE
    .\tools\medir_combates.ps1 -Trecho nina -WhatIf -Verbose
.EXAMPLE
    .\medir_combates.ps1 -Exe '.\Crash Twinsanity.exe' -Dados .\dados -Saida .\resultados
.EXAMPLE
    .\medir_combates.ps1 -Base '.\sem transmissão' -Transmissao '.\com transmissão'
#>
[CmdletBinding(SupportsShouldProcess, DefaultParameterSetName='Medir')]
param(
    [Parameter(ParameterSetName='Medir')][string]$Exe,
    [Parameter(ParameterSetName='Medir')][string]$Dados,
    [ValidateSet('todos', 'basicos', 'ants', 'chase', 'cortex', 'nina', 'dingodile', 'mecha')]
    [string]$Trecho = 'todos',
    [Parameter(ParameterSetName='Medir')][switch]$Oculto,
    [Parameter(ParameterSetName='Medir')][string]$Saida,
    [Parameter(ParameterSetName='Medir')][ValidateSet('Leve', 'Original')][string]$Perfil = 'Leve',
    [Parameter(ParameterSetName='Comparar', Mandatory)][string]$Base,
    [Parameter(ParameterSetName='Comparar', Mandatory)][string]$Transmissao
)
Set-StrictMode -Version 3.0
$ErrorActionPreference = 'Stop'

if ($Perfil -eq 'Original') {
    $aspecto = '4:3'
    $filtro = 'title'
    $textura = '1x'
} else {
    $aspecto = '16:9'
    $filtro = 'bilinear'
    $textura = 'auto'
}

function Get-EquipamentoLocal {
    # Consultas locais opcionais. Nunca exportar objetos CIM inteiros ou números de série.
    $cpu = 'indisponível'
    $nucleos = $ram = $null
    $logicos = [Environment]::ProcessorCount
    try {
        $processadores = @(Get-CimInstance -Query 'SELECT Name,NumberOfCores,NumberOfLogicalProcessors FROM Win32_Processor' -ErrorAction Stop)
        if ($processadores.Count) {
            $cpu = ($processadores.Name | Sort-Object -Unique) -join ', '
            $nucleos = ($processadores | Measure-Object -Property NumberOfCores -Sum).Sum
            $logicos = ($processadores | Measure-Object -Property NumberOfLogicalProcessors -Sum).Sum
        }
    } catch { Write-Verbose 'Modelo de processador indisponível.' }
    try {
        $so = Get-CimInstance -Query 'SELECT TotalVisibleMemorySize FROM Win32_OperatingSystem' -ErrorAction Stop
        $ram = [Math]::Round($so.TotalVisibleMemorySize / 1MB, 1)  # KiB para GiB
    } catch { Write-Verbose 'Quantidade de RAM indisponível.' }
    [pscustomobject]@{ CPU = $cpu; Nucleos = $nucleos; ProcessadoresLogicos = $logicos; RAMVisivelGiB = $ram }
}

function Get-RelogioCombate([string]$Log) {
    # Os totais incluem o estado carregado. A diferença indica se um ciclo
    # precisou avançar mais de um campo durante o trecho de 60 Hz.
    if ($Log -notmatch 'clock: (\d+) boundaries, (\d+) fields,') { return $null }
    $ciclos = [long]$Matches[1]
    $campos = [long]$Matches[2]
    $amostras = [regex]::Matches($Log, '(?m)^\[probe\] @(\d+) pos \(([^)]+)\) [^\r\n]*? clock (\d+) ')
    $ultima = if ($amostras.Count) { $amostras[$amostras.Count - 1].Groups }
    [pscustomobject]@{
        Ciclos = $ciclos; Campos = $campos; DesvioCampos = $campos - $ciclos
        UltimaAmostra = $(if ($ultima) { [long]$ultima[1].Value })
        Posicao = $(if ($ultima) { $ultima[2].Value })
        Tempo = $(if ($ultima) { [long]$ultima[3].Value })
    }
}

function Get-ResumoCombate($Cenario, [string]$Pasta) {
    $log = [IO.File]::ReadAllText((Join-Path $Pasta 'game.log'))
    if (!$log.Contains("--stop-at $($Cenario.Fim) reached") -or
        !$log.Contains("(boundary $($Cenario.Inicio),") -or !$log.Contains("chunk $($Cenario.Area) ")) {
        throw "Reprodução incompleta ou trecho incorreto. Consulte $Pasta\game.log."
    }
    if (!$log.Contains("display: aspect $aspecto,") -or !$log.Contains('text portuguese by name') -or
        !$log.Contains("scale 1x, texture filter $filtro, texture scale $textura, vsync off, frame rate 60,")) {
        throw "Perfil $Perfil de 60 FPS em português não confirmado. Consulte $Pasta\game.log."
    }
    if ($Oculto -and $log -notmatch '(?m)hidden drawable: 1920x1080\r?$') {
        throw "O jogo não confirmou a saída oculta de 1920x1080. Consulte $Pasta\game.log."
    }
    if ($log -notmatch 'renderer started: frame [^,\r\n]+, ([^\r\n]+), (headless|window [^,\r\n]+), render thread on') {
        throw 'O jogo não confirmou o adaptador e a thread de vídeo.'
    }
    $gpu = $Matches[1]
    $janela = $Matches[2]
    if (($janela -eq 'headless') -ne [bool]$Oculto) { throw 'Modo de janela diferente do solicitado.' }
    $relogio = Get-RelogioCombate $log
    $esperados = $Cenario.Fim - $Cenario.Inicio - 130
    Get-TemposCombate $Pasta $Cenario.Nome $gpu $janela $esperados $relogio
}

function Get-TemposCombate($Pasta, $Nome, $GPU, $Janela, $Esperados, $Relogio) {
    $quadros = @(Import-Csv -LiteralPath (Join-Path $Pasta 'frames.csv'))
    # O total usa todos os swaps. O recorte repete a janela de bench_beach.py.
    $n = $quadros.Count - 120 - 10
    if ($n -le 120) { throw "Amostra insuficiente em $Pasta\frames.csv." }
    $carimbos = [long[]]::new($quadros.Count)
    $piorTotal = $maiorJanelaTotal = $maiorJanela = 0L
    $acima25Total = $indicePior = 0
    for ($i = 0; $i -lt $quadros.Count; $i++) {
        $row = $quadros[$i]
        $agora = [long]$row.swap_begin_ns
        if ($row.target_hz -ne '60' -or $agora -le 0 -or [string]::IsNullOrWhiteSpace($row.picture) -or
            ($i -gt 0 -and $agora -le $carimbos[$i - 1])) {
            throw "Registro inválido ou fora de 60 Hz na linha $($i + 2) de frames.csv."
        }
        $carimbos[$i] = $agora
        if ($i -gt 0) {
            $delta = $agora - $carimbos[$i - 1]
            if ($delta -gt 25000000) { $acima25Total++ }
            if ($delta -gt $piorTotal) { $piorTotal = $delta; $indicePior = $i }
        }
        if ($i -ge 60) {
            # 61 carimbos delimitam 60 intervalos consecutivos.
            $duracao = $agora - $carimbos[$i - 60]
            if ($duracao -gt $maiorJanelaTotal) { $maiorJanelaTotal = $duracao }
            if ($i -ge 180 -and $i -lt $quadros.Count - 10 -and $duracao -gt $maiorJanela) { $maiorJanela = $duracao }
        }
    }
    $deltas = [long[]]::new($n - 1)
    $anterior = $quadroAnterior = $ausentes = $repetidos = $recuos = 0L
    $acima25 = 0
    for ($i = 0; $i -lt $n; $i++) {
        $row = $quadros[$i + 120]
        $agora = $carimbos[$i + 120]
        $quadro = [long]$row.picture
        if ($i -eq 0) {
            $primeiro = $quadro
            $inicioNs = $agora
        } else {
            $delta = $agora - $anterior
            $deltas[$i - 1] = $delta
            if ($delta -gt 25000000) { $acima25++ }
            $passo = $quadro - $quadroAnterior
            if ($passo -gt 1) { $ausentes += $passo - 1 }
            elseif ($passo -eq 0) { $repetidos++ }
            elseif ($passo -lt 0) { $recuos++ }
        }
        $anterior = $agora
        $quadroAnterior = $quadro
    }
    [Array]::Sort($deltas)
    # statistics.quantiles(..., n=100), método exclusivo, para n-1 intervalos.
    $pos = 0.99 * $n
    $base = [int][Math]::Floor($pos)
    $p99 = $deltas[$base - 1] + ($deltas[$base] - $deltas[$base - 1]) * ($pos - $base)
    [pscustomobject]@{
        Trecho = $Nome; Adaptador = $GPU; Janela = $Janela; Relogio = $Relogio
        FPS = ($n - 1) * 1e9 / ($anterior - $inicioNs)
        P99Ms = $p99 / 1e6; PiorMs = $deltas[-1] / 1e6; Acima25Ms = $acima25
        MenorFPS60 = 60e9 / $maiorJanela
        QuadrosTotal = $quadros.Count; PiorTotalMs = $piorTotal / 1e6; Acima25MsTotal = $acima25Total
        MenorFPS60Total = 60e9 / $maiorJanelaTotal
        PiorTotalDe = [long]$quadros[$indicePior - 1].picture; PiorTotalAte = [long]$quadros[$indicePior].picture
        Quadros = $n; Esperados = $esperados; Primeiro = $primeiro; Ultimo = $quadroAnterior
        Ausentes = $ausentes; Repetidos = $repetidos; Recuos = $recuos
        Integra = ($n -eq $esperados -and ($ausentes + $repetidos + $recuos) -eq 0)
    }
}

function Invoke-TrechoCombate($Cenario, [string]$Pasta) {
    foreach ($dir in 'mc', 'mods', 'savestates') {
        [IO.Directory]::CreateDirectory((Join-Path $Pasta $dir)) | Out-Null
    }
    $cartao = Join-Path $Cenario.Pasta 'mc-SLUS-20909'
    if (Test-Path -LiteralPath $cartao -PathType Container) {
        Copy-Item -LiteralPath $cartao -Destination (Join-Path $Pasta 'mc-SLUS-20909') -Recurse
    } else {
        [IO.Directory]::CreateDirectory((Join-Path $Pasta 'mc-SLUS-20909')) | Out-Null
    }
    # O limite de 60 Hz é definido na linha de comando, como no atalho leve.
    $config = @"
game.text_language = portuguese
game.speech_language = english
game.slide_steering = retail
video.aspect = $aspecto
video.fullscreen = borderless
video.scale = 1
video.texture_filter = $filtro
video.texture_scale = $textura
video.vsync = off
video.frame_rate = auto
video.interp = on
"@
    [IO.File]::WriteAllText((Join-Path $Pasta 'test.ini'), $config, [Text.Encoding]::ASCII)
    $info = [Diagnostics.ProcessStartInfo]::new()
    $info.FileName = $Exe
    $info.WorkingDirectory = $Pasta
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardError = $true
    $info.RedirectStandardOutput = $true
    $info.Arguments = '--config test.ini --mc-dir mc --mods-dir mods --load-state "{0}" --play-pad "{1}" --trace-player 10 --no-kbm --no-sdl-input --skip-movies --disc-speed console --stop-at {2} --frame-rate 60' -f $Cenario.Estado, $Cenario.Controles, $Cenario.Fim
    # Alterações somente no ambiente do processo filho.
    $vars = $info.EnvironmentVariables
    foreach ($k in @($vars.Keys)) { if ($k -like 'TE_*') { $vars.Remove($k) } }
    $vars['TE_GFX_RENDER_THREAD'] = '1'
    $vars['TE_FRAME_TIMES'] = 'frames.csv'
    if ($Oculto) {
        $info.WindowStyle = [Diagnostics.ProcessWindowStyle]::Hidden
        $info.Arguments += ' --no-audio'
        $vars['TE_GFX_HEADLESS'] = '1'
        $vars['TE_GFX_QA_HD'] = '1'
        $vars['SDL_AUDIODRIVER'] = 'dummy'
    }
    $processo = [Diagnostics.Process]::Start($info)
    try {
        $erros = $processo.StandardError.ReadToEndAsync()
        $saidaJogo = $processo.StandardOutput.ReadToEndAsync()
        $terminou = $processo.WaitForExit(240000)
        if (!$terminou) { $processo.Kill(); $processo.WaitForExit() }
        $log = $erros.GetAwaiter().GetResult() + $saidaJogo.GetAwaiter().GetResult()
        [IO.File]::WriteAllText((Join-Path $Pasta 'game.log'), $log)
        if (!$terminou) { throw "O teste ultrapassou 4 minutos. Consulte $Pasta\game.log." }
        if ($processo.ExitCode -ne 0) { throw "O jogo saiu com código $($processo.ExitCode). Consulte $Pasta\game.log." }
    } finally {
        $processo.Dispose()
    }
}

function Read-MedicaoCombate([string]$Caminho) {
    $item = Get-Item -LiteralPath $Caminho
    if ($item.PSIsContainer) { $item = Get-Item -LiteralPath (Join-Path $item.FullName 'resumo.json') }
    $dadosRodada = Get-Content -LiteralPath $item.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
    # O primeiro kit tinha somente o perfil Leve. Nos kits anteriores os
    # campos do relógio estavam apenas no game.log de cada trecho.
    $modo = if ($dadosRodada.PSObject.Properties['Perfil']) { $dadosRodada.Perfil } else { 'Leve' }
    $cenas = @{}
    foreach ($r in $dadosRodada.Trechos) {
        if ($r.Trecho -notin $selecionados) { continue }
        $dir = Join-Path $item.DirectoryName $r.Trecho
        if (!$r.PSObject.Properties['Relogio']) {
            $arquivoLog = Join-Path $dir 'game.log'
            $relogio = if (Test-Path -LiteralPath $arquivoLog -PathType Leaf) {
                Get-RelogioCombate ([IO.File]::ReadAllText($arquivoLog))
            }
            Add-Member -InputObject $r -NotePropertyName Relogio -NotePropertyValue $relogio
        }
        if (!$r.PSObject.Properties['PiorTotalMs']) {
            if (!(Test-Path -LiteralPath (Join-Path $dir 'frames.csv') -PathType Leaf)) {
                throw "Esta versão do medidor precisa da pasta completa da rodada. Falta $dir\frames.csv."
            }
            $r = Get-TemposCombate $dir $r.Trecho $r.Adaptador $r.Janela $r.Esperados $r.Relogio
        }
        $cenas[$r.Trecho] = $r
    }
    [pscustomobject]@{
        Caminho = $item.FullName; Exe = $dadosRodada.ExeSHA256
        Perfil = $modo; Oculto = $dadosRodada.Oculto; Cenas = $cenas
    }
}

function Compare-MedicaoCombate($Antes, $Depois) {
    $comuns = @($selecionados | Where-Object { $Antes.Cenas.ContainsKey($_) -and $Depois.Cenas.ContainsKey($_) })
    if (!$comuns.Count) { throw "Nenhum trecho em comum para a seleção $Trecho." }
    if ($Antes.Caminho -eq $Depois.Caminho) { Write-Warning 'As duas medições apontam para o mesmo arquivo.' }
    if ($Antes.Exe -ne $Depois.Exe -or $Antes.Perfil -ne $Depois.Perfil -or $Antes.Oculto -ne $Depois.Oculto) {
        Write-Warning 'Versão, perfil ou modo de janela diferentes. Repita com as mesmas condições para isolar a transmissão.'
    }
    if ($comuns.Count -ne $Antes.Cenas.Count -or $comuns.Count -ne $Depois.Cenas.Count) {
        Write-Warning 'A comparação usa somente os trechos presentes nas duas rodadas.'
    }
    "Sem transmissão ($($Antes.Perfil))  ->  Com transmissão ($($Depois.Perfil))"
    foreach ($nome in $comuns) {
        $a = $Antes.Cenas[$nome]
        $b = $Depois.Cenas[$nome]
        if ($a.Adaptador -ne $b.Adaptador -or $a.Janela -ne $b.Janela) {
            Write-Warning "Adaptador ou tamanho de janela diferente em $nome."
        }
        if (!$a.Integra -or !$b.Integra -or $a.Esperados -ne $b.Esperados) {
            Write-Warning "Sequências incompletas ou de duração diferente em $nome. Repita este trecho."
        }
        '{0}   FPS {1:N2} -> {2:N2}   P99 {3:N2} -> {4:N2} ms ({5:+0.00;-0.00;0.00} ms)' -f $nome, $a.FPS, $b.FPS, $a.P99Ms, $b.P99Ms, ($b.P99Ms - $a.P99Ms)
        '    Total   Pior {0:N2} -> {1:N2} ms   >25 ms {2} -> {3}   Mínimo em 60 intervalos {4:N2} -> {5:N2} FPS' -f $a.PiorTotalMs, $b.PiorTotalMs, $a.Acima25MsTotal, $b.Acima25MsTotal, $a.MenorFPS60Total, $b.MenorFPS60Total
        if ($b.Acima25MsTotal -gt $a.Acima25MsTotal) {
            "    Mais picos com transmissão. O maior ocorreu entre os quadros $($b.PiorTotalDe) e $($b.PiorTotalAte)."
        }
        $ra = $a.Relogio
        $rb = $b.Relogio
        if (!$ra -or !$rb) {
            '    Relógio indisponível. Mantenha o game.log junto de cada trecho para conferir os campos.'
            continue
        }
        '    Campos/ciclos {0}/{1} -> {2}/{3}   Diferença {4} -> {5}' -f $ra.Campos, $ra.Ciclos, $rb.Campos, $rb.Ciclos, $ra.DesvioCampos, $rb.DesvioCampos
        if ($ra.Ciclos -ne $rb.Ciclos -or !$ra.UltimaAmostra -or $ra.UltimaAmostra -ne $rb.UltimaAmostra) {
            '    Os registros não terminam na mesma amostra. Repita o trecho para comparar a posição.'
            continue
        }
        if ($ra.DesvioCampos -ne 0 -or $rb.DesvioCampos -ne 0 -or $ra.Tempo -ne $rb.Tempo) {
            "    Desvio no relógio. Tempo do jogo na amostra $($rb.UltimaAmostra)  $($ra.Tempo) -> $($rb.Tempo)."
        } else {
            '    Relógio sem desvio na última amostra.'
        }
        if ($ra.Posicao -ne $rb.Posicao) {
            "    Posição diferente na última amostra  ($($ra.Posicao)) -> ($($rb.Posicao))."
        }
    }
}

$mapa = [ordered]@{
    ants = 'mobs\ants'; chase = 'mobs\chase'; cortex = 'boss\throne'
    nina = 'boss\throne'; dingodile = 'boss\dingodile'; mecha = 'boss\throne'
}
$selecionados = switch ($Trecho) {
    'todos' { $mapa.Keys }
    'basicos' { 'ants', 'chase', 'cortex' }
    default { $Trecho.ToLowerInvariant() }
}
if ($PSCmdlet.ParameterSetName -eq 'Comparar') {
    Compare-MedicaoCombate (Read-MedicaoCombate $Base) (Read-MedicaoCombate $Transmissao)
    return
}

$projeto = Join-Path $PSScriptRoot '..\analysis\rc24'
$usarEstadosDoProjeto = !$Dados -and !(Test-Path -LiteralPath (Join-Path $PSScriptRoot 'dados') -PathType Container)
if (!$Exe) {
    $Exe = Join-Path $PSScriptRoot 'Crash Twinsanity.exe'
    if (!(Test-Path -LiteralPath $Exe -PathType Leaf)) { $Exe = Join-Path $PSScriptRoot '..\PC\Crash Twinsanity.exe' }
}
if (!$Dados) {
    $Dados = Join-Path $PSScriptRoot 'dados'
    if (!(Test-Path -LiteralPath $Dados -PathType Container)) { $Dados = Join-Path $projeto 'final' }
}
if (!$Saida) {
    $Saida = Join-Path $PSScriptRoot 'resultados'
    if (Test-Path -LiteralPath $projeto -PathType Container) { $Saida = Join-Path $projeto 'teste_medidor' }
}
$Exe = (Get-Item -LiteralPath $Exe).FullName
$Saida = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Saida)
$hash = (Get-FileHash -LiteralPath $Exe -Algorithm SHA256).Hash
# Select the state set that matches the executable. A standalone kit
# always uses its own data, as does an explicit -Dados directory.
if ($usarEstadosDoProjeto) {
    foreach ($rodada in 'rc24', 'rc23', 'rc21') {
        $pastaEstados = Join-Path $PSScriptRoot "..\analysis\$rodada\final"
        $manifesto = Join-Path $pastaEstados 'pc-link.json'
        if ((Test-Path -LiteralPath $manifesto -PathType Leaf) -and
            (Get-Content -LiteralPath $manifesto -Raw | ConvertFrom-Json).sha256 -eq $hash) {
            $Dados = (Get-Item -LiteralPath $pastaEstados).FullName
            if (!$PSBoundParameters.ContainsKey('Saida')) { $Saida = Join-Path (Split-Path $Dados -Parent) 'teste_medidor' }
            break
        }
    }
}
$Dados = (Get-Item -LiteralPath $Dados).FullName
$cenarios = foreach ($nome in $selecionados) {
    $origem = Join-Path $Dados $mapa[$nome]
    $dadosEstado = Get-Content -LiteralPath (Join-Path $origem 'state.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    # Nina, Cortex e Mecha compartilham os comandos do trono. Cada fase
    # tem seu estado, intervalo de reprodução e hash próprios.
    $fase = $dadosEstado
    $arquivo = 'start.ps2st'
    if ($mapa[$nome].StartsWith('boss\')) {
        $fase = $dadosEstado.phases.$nome
        if ($nome -in 'nina', 'mecha') { $arquivo = "$nome.ps2st" }
        if ($fase.file -ne $arquivo) { throw "Arquivo de estado inesperado para $nome." }
    }
    $estado = Join-Path $origem $arquivo
    $controles = Join-Path $origem 'stage.padlog'
    if ($hash -ne $dadosEstado.exe_sha256) { throw "O executável e os dados de $nome pertencem a versões diferentes." }
    if ((Get-FileHash -LiteralPath $estado -Algorithm SHA256).Hash -ne $fase.save_sha256 -or
        (Get-FileHash -LiteralPath $controles -Algorithm SHA256).Hash -ne $dadosEstado.pad_sha256) {
        throw "Estado ou comandos de $nome não correspondem a state.json."
    }
    Write-Verbose "$nome  $arquivo  $($fase.start) a $($fase.stop)  SHA256 conferido"
    [pscustomobject]@{
        Nome = $nome; Pasta = $origem; Estado = $estado; Controles = $controles
        Inicio = [int]$fase.start; Fim = [int]$fase.stop; Area = $dadosEstado.area
    }
}
$modo = if ($Oculto) { 'oculto em 1920x1080 e sem áudio' } else { 'visível' }
$titulo = "Combates | $Perfil $aspecto, 60 FPS | $modo"
if (!$PSCmdlet.ShouldProcess($Exe, "$titulo ($($selecionados -join ', ')) em $Saida")) { return }
$destino = Join-Path $Saida ('combates-{0:yyyyMMdd-HHmmss}-{1}' -f (Get-Date), [guid]::NewGuid().ToString('N'))
[IO.Directory]::CreateDirectory($destino) | Out-Null
$texto = Join-Path $destino 'resumo.txt'
$equipamento = Get-EquipamentoLocal
$maquina = "CPU  $($equipamento.CPU)   $($equipamento.ProcessadoresLogicos) processadores lógicos"
if ($equipamento.Nucleos) { $maquina += "   $($equipamento.Nucleos) núcleos" }
if ($equipamento.RAMVisivelGiB) { $maquina += "   RAM visível $($equipamento.RAMVisivelGiB) GiB" }
Write-Host $titulo
Write-Host $maquina
Write-Host "Pasta da medição  $destino"
[IO.File]::WriteAllLines($texto, [string[]]@($titulo, $maquina, "SHA256  $hash"), [Text.Encoding]::UTF8)
$resultados = foreach ($cenario in $cenarios) {
    $pasta = Join-Path $destino $cenario.Nome
    Write-Host "Medindo $($cenario.Nome)..."
    Invoke-TrechoCombate $cenario $pasta
    $r = Get-ResumoCombate $cenario $pasta
    $seq = if ($r.Integra) { 'íntegra' } else { "falhou ($($r.Ausentes) ausentes, $($r.Repetidos) repetidos, $($r.Recuos) recuos)" }
    $linhas = [string[]]@(
        "$($r.Trecho) | $($r.Adaptador) | $($r.Janela)"
        '    Recorte   {0:N2} FPS médios   P99 {1:N2} ms   Pior {2:N2} ms   >25 ms {3}   Mínimo em 60 intervalos {4:N2} FPS' -f $r.FPS, $r.P99Ms, $r.PiorMs, $r.Acima25Ms, $r.MenorFPS60
        '    Total     Pior {0:N2} ms (quadros {1} a {2})   >25 ms {3}   Mínimo em 60 intervalos {4:N2} FPS' -f $r.PiorTotalMs, $r.PiorTotalDe, $r.PiorTotalAte, $r.Acima25MsTotal, $r.MenorFPS60Total
        "    Sequência no recorte $seq ($($r.Quadros)/$($r.Esperados))"
        if ($r.Relogio) {
            '    Relógio   {0} campos para {1} ciclos   Diferença {2} campos' -f $r.Relogio.Campos, $r.Relogio.Ciclos, $r.Relogio.DesvioCampos
        } else { '    O jogo não informou os totais do relógio.' }
    )
    foreach ($linha in $linhas) { Write-Host $linha }
    [IO.File]::AppendAllLines($texto, $linhas, [Text.Encoding]::UTF8)
    $r
}
$json = [ordered]@{
    ExeSHA256 = $hash; Oculto = [bool]$Oculto; Perfil = $Perfil; Equipamento = $equipamento; Trechos = @($resultados)
} | ConvertTo-Json -Depth 4
[IO.File]::WriteAllText((Join-Path $destino 'resumo.json'), $json)
Write-Host "Resumo salvo em $texto"
