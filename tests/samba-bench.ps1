<#
Projeto N2 - Experimento de desempenho do servico exclusivo (opcao 9, Samba/SMB).

Mede leitura e escrita CONCORRENTES a partir do Windows (cliente real, rede
host-only 192.168.56.0/24) e compara com SFTP/SCP (OpenSSH) no mesmo servidor
e mesmo diretorio. Nao guarda senhas: a sessao SMB deve ser aberta antes com
"net use" (credencial digitada/fornecida fora deste script) e o SCP usa a chave
SSH ja existente.

Uso:
  net use \\192.168.56.10\experimento /user:n2smb_rw *      (senha pedida)
  .\tests\samba-bench.ps1 -Prepare
  .\tests\samba-bench.ps1 -OutDir evidencias\samba-experimento
#>
param(
    [string]$Server = "192.168.56.10",
    [string]$Share = "experimento",
    [string]$SshUser = "ronald",
    [string]$SshKey = "$env:USERPROFILE\.ssh\console_n2_ed25519",
    [int[]]$SizesMB = @(1, 10, 100),
    [int[]]$Concurrency = @(1, 2, 4),
    [int]$Reps = 3,
    [string[]]$Protocols = @("smb", "sftp"),
    [string]$OutDir = "evidencias\samba-experimento",
    [switch]$Prepare
)
$ErrorActionPreference = "Stop"
$RemoteDir = "/srv/samba/$Share"
$Unc = "\\$Server\$Share"
$Ssh = @("-i", $SshKey, "-o", "BatchMode=yes", "$SshUser@$Server")
$maxC = ($Concurrency | Measure-Object -Maximum).Maximum

function Invoke-Remote([string]$cmd) { & ssh @Ssh $cmd }

if ($Prepare) {
    # Arquivos de leitura gerados NO SERVIDOR (dados aleatorios, um arquivo unico por cliente/repeticao)
    $sizes = $SizesMB -join " "
    $cmd = "set -e; cd $RemoteDir; rm -f r_*.bin w_*.bin; for s in $sizes; do head -c `${s}M /dev/urandom > base_`${s}.bin; " +
           "for c in $($Concurrency -join ' '); do for r in `$(seq 1 $Reps); do for k in `$(seq 1 `$c); do cp base_`${s}.bin r_`${s}MB_c`${c}_r`${r}_k`${k}.bin; done; done; done; done; rm -f base_*.bin; sync; du -sh $RemoteDir; ls | wc -l"
    Invoke-Remote $cmd
    return
}

New-Item -ItemType Directory -Force $OutDir | Out-Null
$Local = Join-Path $env:TEMP "n2bench"
New-Item -ItemType Directory -Force $Local | Out-Null
foreach ($s in $SizesMB) {
    $f = Join-Path $Local "src_$s.bin"
    if (-not (Test-Path $f) -or (Get-Item $f).Length -ne $s * 1MB) {
        $buf = New-Object byte[] ($s * 1MB); (New-Object Random 42).NextBytes($buf); [IO.File]::WriteAllBytes($f, $buf)
    }
}
if (($Protocols -contains "smb") -and -not (Test-Path $Unc)) { throw "Sessao SMB ausente: execute 'net use $Unc /user:<usuario> *' antes." }

function Get-CpuTicks { $l = (Invoke-Remote "head -1 /proc/stat") -split "\s+"; $v = $l[1..8] | ForEach-Object { [long]$_ }; @{ total = ($v | Measure-Object -Sum).Sum; idle = $v[3] + $v[4] } }

$job = {
    param($proto, $op, $src, $dst, $startAt, $sshKey, $remote)
    while ([DateTime]::UtcNow -lt $startAt) { Start-Sleep -Milliseconds 5 }
    $t0 = [DateTime]::UtcNow; $ok = $true; $err = ""
    try {
        if ($proto -eq "smb") { [IO.File]::Copy($src, $dst, $true) }
        else {
            $a = if ($op -eq "write") { @($src, "${remote}:$dst") } else { @("${remote}:$src", $dst) }
            & scp -q -i $sshKey -o BatchMode=yes @a 2>&1 | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "scp saiu com $LASTEXITCODE" }
        }
    } catch { $ok = $false; $err = $_.Exception.Message }
    $t1 = [DateTime]::UtcNow
    [pscustomobject]@{ start = $t0; end = $t1; ok = $ok; err = $err }
}

$rows = New-Object System.Collections.Generic.List[object]
$sum = New-Object System.Collections.Generic.List[object]
foreach ($proto in $Protocols) { foreach ($op in "write", "read") { foreach ($s in $SizesMB) { foreach ($c in $Concurrency) { foreach ($r in 1..$Reps) {
    $cpu0 = Get-CpuTicks
    # largada sincronizada: tempo suficiente para todos os processos de job subirem
    $startAt = [DateTime]::UtcNow.AddSeconds(2 + 1.5 * $c)
    $jobs = foreach ($k in 1..$c) {
        $name = "${s}MB_c${c}_r${r}_k${k}.bin"
        if ($op -eq "write") {
            $src = Join-Path $Local "src_$s.bin"
            $dst = if ($proto -eq "smb") { "$Unc\w_smb_$name" } else { "$RemoteDir/w_sftp_$name" }
        } else {
            $src = if ($proto -eq "smb") { "$Unc\r_$name" } else { "$RemoteDir/r_$name" }
            $dst = Join-Path $Local "dl_${proto}_$k.bin"
        }
        Start-Job -ScriptBlock $job -ArgumentList $proto, $op, $src, $dst, $startAt, $SshKey, "$SshUser@$Server"
    }
    $res = $jobs | Wait-Job | Receive-Job; $jobs | Remove-Job
    $cpu1 = Get-CpuTicks
    $dt = $cpu1.total - $cpu0.total
    $busy = if ($dt -gt 0) { [math]::Round(100 * (1 - ($cpu1.idle - $cpu0.idle) / $dt), 1) } else { 0 }
    $k = 0
    foreach ($x in $res) {
        $k++; $sec = ($x.end - $x.start).TotalSeconds
        $rows.Add([pscustomobject]@{ proto = $proto; op = $op; size_mb = $s; conc = $c; rep = $r; client = $k; ok = $x.ok
            seconds = [math]::Round($sec, 3); mbps = if ($sec -gt 0) { [math]::Round($s / $sec, 2) } else { 0 }; err = $x.err })
    }
    $wall = (($res | ForEach-Object end | Measure-Object -Maximum).Maximum - ($res | ForEach-Object start | Measure-Object -Minimum).Minimum).TotalSeconds
    $okAll = -not ($res | Where-Object { -not $_.ok })
    $sum.Add([pscustomobject]@{ proto = $proto; op = $op; size_mb = $s; conc = $c; rep = $r; ok = $okAll
        wall_s = [math]::Round($wall, 3); agg_mbps = [math]::Round($s * $c / $wall, 2); cpu_busy_pct = $busy })
    Write-Host ("{0,-4} {1,-5} {2,4} MB  c={3}  rep={4}  agregado={5,8:N2} MB/s  cpu={6,5}%  ok={7}" -f $proto, $op, $s, $c, $r, ($s * $c / $wall), $busy, $okAll)
} } } } }

$rows | Export-Csv -NoTypeInformation -Encoding UTF8 (Join-Path $OutDir "medicoes-por-cliente.csv")
$sum | Export-Csv -NoTypeInformation -Encoding UTF8 (Join-Path $OutDir "medicoes-agregadas.csv")

# Resumo: media e desvio-padrao (amostral) das repeticoes
$resumo = $sum | Group-Object proto, op, size_mb, conc | ForEach-Object {
    $g = $_.Group; $v = $g.agg_mbps; $n = $v.Count; $m = ($v | Measure-Object -Average).Average
    $sd = if ($n -gt 1) { [math]::Sqrt((($v | ForEach-Object { ($_ - $m) * ($_ - $m) }) | Measure-Object -Sum).Sum / ($n - 1)) } else { 0 }
    $pc = $rows | Where-Object { $_.proto -eq $g[0].proto -and $_.op -eq $g[0].op -and $_.size_mb -eq $g[0].size_mb -and $_.conc -eq $g[0].conc }
    [pscustomobject]@{ proto = $g[0].proto; op = $g[0].op; size_mb = $g[0].size_mb; conc = $g[0].conc; n = $n
        agg_mbps_media = [math]::Round($m, 2); agg_mbps_dp = [math]::Round($sd, 2)
        por_cliente_mbps_media = [math]::Round(($pc.mbps | Measure-Object -Average).Average, 2)
        cpu_media_pct = [math]::Round(($g.cpu_busy_pct | Measure-Object -Average).Average, 1)
        falhas = ($g | Where-Object { -not $_.ok }).Count }
}
$resumo | Export-Csv -NoTypeInformation -Encoding UTF8 (Join-Path $OutDir "resumo.csv")
$resumo | Format-Table -AutoSize | Out-String -Width 200 | Tee-Object (Join-Path $OutDir "resumo.txt")
Remove-Item -Recurse -Force $Local
