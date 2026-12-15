#requires -Version 5.1
<#
.SYNOPSIS
    Mede o intervalo entre apresentações do jogo, sem capturar imagem ou áudio.
.DESCRIPTION
    Deixe este arquivo junto de Crash Twinsanity.exe ou em tools, ao lado da pasta PC.
    Jogue o trecho de interesse e feche o jogo normalmente. O CSV e o resumo ficam
    junto do executável. O jogo usa as preferências atuais, inclusive a taxa de quadros.
.EXAMPLE
    .\medir_60fps.ps1
.EXAMPLE
    .\medir_60fps.ps1 -Leve60
    Usa o mesmo perfil e limite do atalho Modo leve 60 FPS.
.EXAMPLE
    .\medir_60fps.ps1 -Csv .\frames.csv
    Analisa um registro existente sem abrir o jogo nem gravar arquivos.
#>
[CmdletBinding(SupportsShouldProcess, DefaultParameterSetName='Jogar')]
param(
    [Parameter(ParameterSetName='Ler', Mandatory)][ValidateNotNullOrEmpty()][string]$Csv,
    [Parameter(ParameterSetName='Jogar')][switch]$Leve60
)

Set-StrictMode -Version 3.0
$ErrorActionPreference = 'Stop'
$medir = -not $PSBoundParameters.ContainsKey('Csv')
if ($medir) {
    $nome = 'Crash Twinsanity.exe'
    $caminho = Join-Path $PSScriptRoot $nome
    if (-not (Test-Path -LiteralPath $caminho -PathType Leaf)) {
        $caminho = Join-Path $PSScriptRoot "..\PC\$nome"
    }
    if (-not (Test-Path -LiteralPath $caminho -PathType Leaf)) {
        throw "Coloque o medidor ao lado de $nome ou na pasta tools do projeto."
    }
    $jogo = Get-Item -LiteralPath $caminho
    if ($Leve60 -and !(Test-Path -LiteralPath (Join-Path $jogo.DirectoryName 'userdata\leve.ini') -PathType Leaf)) {
        throw 'O perfil userdata\leve.ini do Modo leve está ausente.'
    }
    if (-not $PSCmdlet.ShouldProcess($jogo.FullName, 'Abrir o jogo e medir as apresentações')) { return }

    # O nome relativo em ASCII também funciona em pastas com acentos no Windows.
    $arquivo = 'fps-{0:yyyyMMdd-HHmmss}-{1}.csv' -f (Get-Date), [guid]::NewGuid().ToString('N').Substring(0, 8)
    $Csv = Join-Path $jogo.DirectoryName $arquivo
    $inicio = [Diagnostics.ProcessStartInfo]::new()
    $inicio.FileName = $jogo.FullName
    $inicio.WorkingDirectory = $jogo.DirectoryName
    $inicio.UseShellExecute = $false
    if ($Leve60) { $inicio.Arguments = '--config userdata/leve.ini --frame-rate 60' }
    $inicio.EnvironmentVariables['TE_FRAME_TIMES'] = $arquivo
    Write-Host 'Jogue o trecho que deseja medir e feche o jogo normalmente para ver o resultado.'
    $processo = [Diagnostics.Process]::Start($inicio)
    try {
        $processo.WaitForExit()
        if ($processo.ExitCode -ne 0) {
            Write-Warning "O jogo encerrou com código $($processo.ExitCode). O registro pode estar incompleto."
        }
    } finally {
        $processo.Dispose()
    }
    if (-not (Test-Path -LiteralPath $Csv -PathType Leaf)) {
        throw 'O jogo não gerou o CSV. Confira se a versão suporta TE_FRAME_TIMES e se a pasta permite gravação.'
    }
}

$Csv = (Get-Item -LiteralPath $Csv).FullName
$intervalos = [Collections.Generic.List[long]]::new()
$amostras = $invalidas = $interrupcoes = $acima25 = $acima33 = 0
$anterior = $tempo = $pausas = $maiorPausa = 0L
$quadroAnterior = $faltando = $repetidos = $reinicios = 0L
$leitor = [IO.File]::OpenText($Csv)
try {
    # TE_FRAME_TIMES escreve só números. Localize as colunas pelo cabeçalho
    # porque algumas versões incluem campos adicionais de diagnóstico.
    $cabecalho = ([string]$leitor.ReadLine()).Split(',')
    $swap = [Array]::IndexOf($cabecalho, 'swap_begin_ns')
    $picture = [Array]::IndexOf($cabecalho, 'picture')
    $alvo = [Array]::IndexOf($cabecalho, 'target_hz')
    if ($swap -lt 0) { throw 'O CSV precisa da coluna swap_begin_ns do port.' }
    $contarQuadros = $picture -ge 0 -and $alvo -ge 0
    while ($null -ne ($linha = $leitor.ReadLine())) {
        $campos = $linha.Split(',')
        $agora = 0L
        if ($campos.Length -ne $cabecalho.Length -or
            -not [long]::TryParse($campos[$swap], [ref]$agora) -or $agora -le 0) {
            $invalidas++
            $anterior = 0L
            continue
        }
        $quadro = 0L
        if ($contarQuadros -and ($campos[$alvo] -ne '60' -or
            -not [long]::TryParse($campos[$picture], [ref]$quadro) -or $quadro -lt 0)) {
            # Em outros modos o jogo pode omitir ou interpolar quadros de propósito.
            $contarQuadros = $false
        }
        $amostras++
        if ($anterior -gt 0) {
            $delta = $agora - $anterior
            if ($delta -le 0) {
                $reinicios++
            } else {
                if ($contarQuadros) {
                    $passo = $quadro - $quadroAnterior
                    if ($passo -gt 1) { $faltando += $passo - 1 }
                    elseif ($passo -eq 0) { $repetidos++ }
                    elseif ($passo -lt 0) { $reinicios++ }
                }
                if ($delta -gt 1000000000) {
                    $interrupcoes++
                    $pausas += $delta
                    if ($delta -gt $maiorPausa) { $maiorPausa = $delta }
                } else {
                    $intervalos.Add($delta)
                    $tempo += $delta
                    if ($delta -gt 25000000) { $acima25++ }
                    if ($delta -gt 33000000) { $acima33++ }
                }
            }
        }
        $anterior = $agora
        $quadroAnterior = $quadro
    }
} finally {
    $leitor.Dispose()
}

$n = $intervalos.Count
if ($n -eq 0) { throw "Sem intervalos válidos de até 1 s. Amostras $amostras, inválidas $invalidas, interrupções $interrupcoes." }
$intervalos.Sort()
$meio = $n -shr 1
$mediana = $intervalos[$meio]
if ($n % 2 -eq 0) { $mediana = ($mediana + $intervalos[$meio - 1]) / 2.0 }
$p99 = $intervalos[[int][Math]::Ceiling(0.99 * $n) - 1]
$resumo = @(
    'Crash Twinsanity | Intervalos entre apresentações'
    "Registro  $Csv"
    "Amostras  $amostras válidas, $invalidas inválidas, $reinicios reinícios de sequência"
    'FPS médio com interrupções  {0:N2}' -f (($n + $interrupcoes) * 1e9 / ($tempo + $pausas))
    'Interrupções acima de 1 s  {0} (total {1:N2} s, maior {2:N2} s)' -f $interrupcoes, ($pausas / 1e9), ($maiorPausa / 1e9)
    ''
    'Sem as interrupções  {0} intervalos em {1:N2} s' -f $n, ($tempo / 1e9)
    'FPS médio  {0:N2}' -f ($n * 1e9 / $tempo)
    'Mediana  {0:N3} ms    P99  {1:N3} ms    Máximo  {2:N3} ms' -f ($mediana / 1e6), ($p99 / 1e6), ($intervalos[$n - 1] / 1e6)
    "Picos acima de 25 ms  $acima25    Acima de 33 ms  $acima33"
    if ($contarQuadros) {
        "Sequência a 60 Hz  Quadros ausentes $faltando    Repetidos $repetidos"
    } else {
        'A contagem de quadros ausentes exige as colunas picture e target_hz com alvo fixo de 60 Hz.'
    }
    if ($n -lt 100) { 'Amostra curta. Para avaliar o P99, registre pelo menos 100 intervalos.' }
)
if ($medir) {
    $relatorio = [IO.Path]::ChangeExtension($Csv, '.txt')
    [IO.File]::WriteAllLines($relatorio, [string[]]$resumo, [Text.Encoding]::UTF8)
    Write-Host "Resumo salvo em $relatorio"
}
$resumo
