param([ValidateSet('Key','Run')][string]$Mode)
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_OS -ne 'Windows' -or $env:GITHUB_REPOSITORY -cne 'Jorrob98/PROVA2026' -or $env:GITHUB_REF -cne 'refs/heads/patente-windows-elenco-tablet-lab-20261210') { throw 'Wrong isolated runner' }
if ($env:GITHUB_RUN_ID -notmatch '^[0-9]+$' -or $env:GITHUB_RUN_ATTEMPT -notmatch '^[0-9]+$') { throw 'Invalid run scope' }
$dir = Join-Path $env:RUNNER_TEMP "ps-roster-$($env:GITHUB_RUN_ID)-$($env:GITHUB_RUN_ATTEMPT)"
$rsa = [System.Security.Cryptography.RSA]::Create()
if ($Mode -eq 'Key') {
  if (Test-Path -LiteralPath $dir) { throw 'Fresh workspace required' }
  New-Item -ItemType Directory -Path $dir | Out-Null
  $rsa.KeySize = 3072
  $p = $rsa.ExportParameters($true)
  $priv = @{}
  foreach ($n in ('D','DP','DQ','Exponent','InverseQ','Modulus','P','Q')) { $priv[$n] = [Convert]::ToBase64String($p.$n) }
  $priv | ConvertTo-Json -Compress | Set-Content -LiteralPath (Join-Path $dir 'local.private.json') -Encoding utf8NoBOM
  $meta = @{ run=$env:GITHUB_RUN_ID; attempt=$env:GITHUB_RUN_ATTEMPT; sha=$env:GITHUB_SHA; nonce=[Guid]::NewGuid().ToString('N'); public=[Convert]::ToBase64String($rsa.ExportSubjectPublicKeyInfo()) }
  $meta | ConvertTo-Json -Compress | Set-Content -LiteralPath (Join-Path $dir 'handoff.json') -Encoding utf8NoBOM
  $rsa.Dispose()
  return
}
try {
  $meta = Get-Content -Raw -LiteralPath (Join-Path $dir 'handoff.json') | ConvertFrom-Json
  if ($meta.nonce -notmatch '^[a-f0-9]{32}$' -or $meta.run -cne $env:GITHUB_RUN_ID -or $meta.sha -cne $env:GITHUB_SHA -or $meta.attempt -cne $env:GITHUB_RUN_ATTEMPT) { throw 'Wrong handoff scope' }
  $root = "https://raw.githubusercontent.com/Jorrob98/PROVA2026/patente-windows-elenco-tablet-lab-20261210/ci-roster-payload/$($meta.run)-$($meta.nonce).json"
  $stop = [DateTime]::UtcNow.AddMinutes(6)
  $sealed = $null
  do {
    try {
      $reply = Invoke-WebRequest -UseBasicParsing -Uri ($root + '?v=' + [DateTime]::UtcNow.Ticks) -TimeoutSec 10
      if ($reply.StatusCode -eq 200) { $sealed = $reply.Content; break }
    } catch { Start-Sleep -Seconds 4 }
  } while ([DateTime]::UtcNow -lt $stop)
  if (!$sealed -or $sealed.Length -gt 750000) { throw 'Missing or invalid encrypted test bundle' }
  $package = $sealed | ConvertFrom-Json
  $private = Get-Content -Raw -LiteralPath (Join-Path $dir 'local.private.json') | ConvertFrom-Json
  $p = [System.Security.Cryptography.RSAParameters]::new()
  foreach ($n in ('D','DP','DQ','Exponent','InverseQ','Modulus','P','Q')) { $p.$n = [Convert]::FromBase64String($private.$n) }
  $rsa.ImportParameters($p)
  $key = $rsa.Decrypt([Convert]::FromBase64String($package.key),[System.Security.Cryptography.RSAEncryptionPadding]::OaepSHA256)
  $aad = [Text.Encoding]::UTF8.GetBytes("ps-roster-lab/$($meta.run)/$($meta.attempt)/$($meta.nonce)")
  $ct = [Convert]::FromBase64String($package.cipher)
  $output = [byte[]]::new($ct.Length)
  $cipher = [System.Security.Cryptography.AesGcm]::new($key,16)
  try {
    $cipher.Decrypt([Convert]::FromBase64String($package.iv),$ct,[Convert]::FromBase64String($package.tag),$output,$aad)
    [IO.File]::WriteAllBytes((Join-Path $dir 'bundle.zip'),$output)
  } finally { $cipher.Dispose(); [Array]::Clear($key); [Array]::Clear($output) }
  $url = 'https://raw.githubusercontent.com/Jorrob98/PROVA2026/ca49f02e6b23eebbbff970bf081854beec2f2c83/patente-studio-maintenance-0913-ci/verified/PatenteStudio-Originale-LAN-0.9.13-Windows.exe'
  Invoke-WebRequest -UseBasicParsing -Uri $url -TimeoutSec 55 -OutFile (Join-Path $dir 'stable.exe')
  python (Join-Path $PSScriptRoot 'unpack-draft.py') $dir
  if ($LASTEXITCODE -ne 0) { throw 'Exact draft input validation failed' }
  python (Join-Path $PSScriptRoot 'pilot-sealed.py') --old (Join-Path $dir 'stable.exe') --new (Join-Path $dir 'PatenteStudio-Originale-LAN-0.9.14-Windows.exe') --manifest (Join-Path $dir 'update.json')
  if ($LASTEXITCODE -ne 0) { throw 'Private Windows LAN pilot failed' }
} finally {
  $rsa.Dispose()
  if (Test-Path -LiteralPath $dir) { Remove-Item -LiteralPath $dir -Recurse -Force }
}
