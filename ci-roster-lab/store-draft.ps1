param([Parameter(Mandatory=$true)][string]$Directory)
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_REPOSITORY -cne 'Jorrob98/PROVA2026' -or $env:GITHUB_REF -cne 'refs/heads/patente-windows-elenco-tablet-lab-20261210') { throw 'Wrong isolated release preparation branch' }
$repo='Jorrob98/PROVA2026'
$tag='patente-studio-pc-0.9.14'
$name='PatenteStudio-Originale-LAN-0.9.14-Windows.exe'
$sha='b078a7df831b22219abf8a9ed638f98627bd31dc41557e86ac8ae18408e31a5a'
$manifestSha='98e09726a105395a101e3cf06d63a162b21d549d50667b03698d9d2ecd464cad'
$exe=Join-Path $Directory $name
$manifest=Join-Path $Directory 'update.json'
if ((Get-FileHash $exe -Algorithm SHA256).Hash -ne $sha -or (Get-FileHash $manifest -Algorithm SHA256).Hash -ne $manifestSha) { throw 'Input SHA mismatch' }
$stored = @(gh api "repos/$repo/releases?per_page=100" --paginate --jq ".[] | select(.tag_name == `"$tag`") | .id")
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect release tags' }
if ($stored.Count -ne 0) { throw 'Release or draft already exists; refusing overwrite' }
$notes='Solo elenco dei tablet tra PC sullo stesso archivio. Candidato collaudato su Windows e SMB in laboratorio (GitHub Actions 48547681304). Non pubblicare prima di concordare il canale di collaudo in agenzia; non include correzioni foto o Android.'
gh release create $tag $exe $manifest --repo $repo --target c17a5bf8364b64b6a48fe1876ffc2ee03a68aeb8 --title "Patente Studio PC 0.9.14 - elenco tablet" --notes $notes --draft --prerelease --latest=false
if ($LASTEXITCODE -ne 0) { throw 'Private draft creation failed' }
$matching=@(gh api "repos/$repo/releases?per_page=100" --paginate --jq ".[] | select(.tag_name == `"$tag`")")
if ($LASTEXITCODE -ne 0 -or $matching.Count -ne 1) { throw 'Could not verify unique draft' }
$m=$matching[0] | ConvertFrom-Json
if (!$m.draft -or !$m.prerelease -or $m.published_at -or @($m.assets).Count -ne 2) { throw 'Release is not the expected non-public draft' }
$a=$m.assets | Where-Object name -CEQ $name
$b=$m.assets | Where-Object name -CEQ 'update.json'
if ($a.size -ne 43859968 -or $b.size -ne (Get-Item $manifest).Length) { throw 'Draft asset size mismatch' }
if ($a.digest -cne "sha256:$sha" -or $b.digest -cne "sha256:$manifestSha") { throw 'GitHub asset digest missing or different' }
Write-Output ("PASS draft verified: ID {0}; two exact assets, draft=true, published_at=null" -f $m.id)
