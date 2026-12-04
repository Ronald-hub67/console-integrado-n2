<#
Projeto N2 - T-EXT-02 (Samba, opcao 9): falha controlada, diagnostico, correcao e reteste.
Etapas executadas no CLIENTE Windows; a correcao e feita no CONSOLE (painel /samba e /servicos).
  -Etapa encher   : grava ate a cota estourar (falha esperada)
  -Etapa retestar : grava de novo apos a correcao (sucesso esperado)
  -Etapa acessar  : apenas lista o compartilhamento (usado com o smbd parado/religado)
Senhas lidas de JSON temporario fora do Git.
#>
param(
    [Parameter(Mandatory)][ValidateSet("encher", "retestar", "acessar")][string]$Etapa,
    [Parameter(Mandatory)][string]$CredFile,
    [string]$Server = "192.168.56.10",
    [int]$ArquivoMB = 12
)
$cred = Get-Content $CredFile -Raw | ConvertFrom-Json
$Net = Join-Path $env:SystemRoot "System32\net.exe"
$share = "\\$Server\cota-teste"
& $Net use $share /delete /y 2>$null | Out-Null
& $Net use $share $cred.n2smb_rw /user:n2smb_rw /persistent:no 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) { "conexao: FALHOU (net use saiu com $LASTEXITCODE)"; return }

function Write-Blob($nome) {
    $src = Join-Path $env:TEMP "n2falha-$ArquivoMB.bin"
    $b = New-Object byte[] ($ArquivoMB * 1MB); (New-Object Random 11).NextBytes($b); [IO.File]::WriteAllBytes($src, $b)
    try {
        Copy-Item $src "$share\$nome" -ErrorAction Stop
        $ok = (Get-FileHash $src).Hash -eq (Get-FileHash "$share\$nome").Hash
        "gravar $nome ($ArquivoMB MB): SUCESSO (SHA-256 confere: $ok)"
    } catch {
        $e = $_.Exception; while ($e.InnerException) { $e = $e.InnerException }
        Remove-Item "$share\$nome" -ErrorAction SilentlyContinue
        "gravar $nome ($ArquivoMB MB): FALHOU -> $($e.Message.Trim())"
    } finally { Remove-Item $src -ErrorAction SilentlyContinue }
}

switch ($Etapa) {
    "encher"   { Write-Blob "lote-1.bin"; Write-Blob "lote-2.bin" }
    "retestar" { Write-Blob "lote-2.bin" }
    "acessar"  {
        try { $n = (Get-ChildItem $share -ErrorAction Stop | Measure-Object).Count; "listar ${share}: SUCESSO ($n arquivos)" }
        catch { "listar ${share}: FALHOU -> $($_.Exception.Message.Trim())" }
    }
}
& $Net use $share /delete /y 2>$null | Out-Null
