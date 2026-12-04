<#
Projeto N2 - T-EXT-01 (servico exclusivo Samba, opcao 9)
Prova, a partir do cliente Windows real (rede host-only), acesso permitido,
somente leitura, negado, senha errada, integridade e limite de cota.
As senhas NAO ficam no repositorio: sao lidas de um JSON temporario fora do Git
({"n2smb_rw": "...", "n2smb_ro": "..."}) ou pedidas interativamente.

Uso: .\tests\samba-acesso.ps1 -CredFile C:\caminho\fora-do-git\smbcreds.json
#>
param(
    [string]$Server = "192.168.56.10",
    [string]$CredFile = "",
    [int]$CotaExcessoMB = 40
)
$ErrorActionPreference = "Continue"
if ($CredFile) { $cred = Get-Content $CredFile -Raw | ConvertFrom-Json }
else {
    $cred = [pscustomobject]@{
        n2smb_rw = (Get-Credential -UserName n2smb_rw -Message "Senha SMB").GetNetworkCredential().Password
        n2smb_ro = (Get-Credential -UserName n2smb_ro -Message "Senha SMB").GetNetworkCredential().Password
    }
}
$Net = Join-Path $env:SystemRoot "System32\net.exe"
$tmp = Join-Path $env:TEMP "n2acesso"
New-Item -ItemType Directory -Force $tmp | Out-Null
$f5 = Join-Path $tmp "arquivo-5MB.bin"
$buf = New-Object byte[] (5MB); (New-Object Random 7).NextBytes($buf); [IO.File]::WriteAllBytes($f5, $buf)
$results = New-Object System.Collections.Generic.List[object]
$script:conectado = $null

function Invoke-Net {
    $o = & $Net @args 2>&1 | ForEach-Object { "$_" }
    $code = $LASTEXITCODE
    $msg = (($o | Where-Object { $_ -and ($_ -notmatch '^\s*$') -and ($_ -notmatch 'RemoteException') }) -join " ").Trim()
    return @{ code = $code; msg = $msg }
}
function Disconnect-All {
    foreach ($p in @($script:conectado, "\\$Server\IPC$")) { if ($p) { Invoke-Net use $p /delete /y | Out-Null } }
    $script:conectado = $null
}
function Connect-Share($share, $user) {
    Disconnect-All
    $r = Invoke-Net use "\\$Server\$share" $cred.$user "/user:$user" /persistent:no
    if ($r.code -eq 0) { $script:conectado = "\\$Server\$share" }
    return @{ ok = ($r.code -eq 0); msg = $r.msg }
}
function Add-Result($id, $desc, $esperado, $obtido, $passou) {
    $res = if ($passou) { "APROVADO" } else { "REPROVADO" }
    $results.Add([pscustomobject]@{ caso = $id; descricao = $desc; esperado = $esperado; obtido = $obtido; resultado = $res })
    Write-Host ("[{0}] {1}: {2}" -f $res, $id, $obtido)
}
function Try-Op([scriptblock]$sb) {
    try { & $sb; return "sucesso" }
    catch { $e = $_.Exception; while ($e.InnerException) { $e = $e.InnerException }; return $e.Message.Trim() }
}
$negado = 'negado|denied'

# A. n2smb_rw (write list) le e grava em cota-teste
$c = Connect-Share "cota-teste" "n2smb_rw"
Add-Result "A1" "n2smb_rw conecta em cota-teste" "conecta" $(if ($c.ok) { "conectou" } else { $c.msg }) $c.ok
$r = Try-Op { Copy-Item $f5 "\\$Server\cota-teste\rw-5MB.bin" -ErrorAction Stop }
Add-Result "A2" "n2smb_rw grava 5 MB" "sucesso" $r ($r -eq "sucesso")
$h1 = (Get-FileHash $f5).Hash
$h2 = if (Test-Path "\\$Server\cota-teste\rw-5MB.bin") { (Get-FileHash "\\$Server\cota-teste\rw-5MB.bin").Hash } else { "" }
Add-Result "A3" "integridade SHA-256 local x servidor" "iguais" $(if ($h1 -eq $h2) { "iguais ($($h1.Substring(0,16))...)" } else { "diferentes" }) ($h1 -eq $h2)

# Q. Cota: gravar acima do limite
$big = Join-Path $tmp "excesso.bin"
$b = New-Object byte[] ($CotaExcessoMB * 1MB); (New-Object Random 9).NextBytes($b); [IO.File]::WriteAllBytes($big, $b)
$r = Try-Op { Copy-Item $big "\\$Server\cota-teste\excesso-${CotaExcessoMB}MB.bin" -ErrorAction Stop }
Add-Result "Q1" "n2smb_rw grava $CotaExcessoMB MB numa cota de 32 MB" "recusado por falta de espaco" $r ($c.ok -and $r -match 'espa|space|disco|disk')
Remove-Item "\\$Server\cota-teste\excesso-${CotaExcessoMB}MB.bin" -ErrorAction SilentlyContinue

# R. n2smb_ro: somente leitura em cota-teste
$c = Connect-Share "cota-teste" "n2smb_ro"
Add-Result "R1" "n2smb_ro conecta em cota-teste" "conecta" $(if ($c.ok) { "conectou" } else { $c.msg }) $c.ok
$r = Try-Op { Copy-Item "\\$Server\cota-teste\rw-5MB.bin" (Join-Path $tmp "lido.bin") -ErrorAction Stop }
Add-Result "R2" "n2smb_ro le arquivo" "sucesso" $r ($r -eq "sucesso")
$r = Try-Op { Copy-Item $f5 "\\$Server\cota-teste\ro-tentativa.bin" -ErrorAction Stop }
Add-Result "R3" "n2smb_ro tenta gravar (fora da write list)" "acesso negado" $r ($c.ok -and $r -match $negado)
$r = Try-Op { Remove-Item "\\$Server\cota-teste\rw-5MB.bin" -ErrorAction Stop }
$aindaExiste = Test-Path "\\$Server\cota-teste\rw-5MB.bin"
Add-Result "R4" "n2smb_ro tenta apagar arquivo" "acesso negado, arquivo mantido" "$r (arquivo existe: $aindaExiste)" ($c.ok -and $aindaExiste -and $r -match $negado)

# N. Negativas de autenticacao/autorizacao
$c = Connect-Share "experimento" "n2smb_ro"
Add-Result "N1" "n2smb_ro conecta em experimento (fora de valid users)" "acesso negado" $(if ($c.ok) { "conectou" } else { $c.msg }) ((-not $c.ok) -and $c.msg -match "$negado|erro de sistema 5|system error 5")
Disconnect-All
$r = Invoke-Net use "\\$Server\cota-teste" "senha-errada" "/user:n2smb_rw" /persistent:no
Add-Result "N2" "n2smb_rw com senha errada" "logon negado" $r.msg ($r.code -ne 0 -and $r.msg -match '1326|senha|password')

Disconnect-All
Remove-Item -Recurse -Force $tmp
$results | Format-Table -AutoSize -Wrap | Out-String -Width 220
