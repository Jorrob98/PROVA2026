param([Parameter(Mandatory=$true)][string]$Directory)
$ErrorActionPreference='Stop'
$root=Resolve-Path $Directory
Push-Location $root
try {
 $url='https://github.com/electron/electron/releases/download/v45.7.0/electron-v45.7.0-win32-x64.zip'
 Invoke-WebRequest -UseBasicParsing -Uri $url -TimeoutSec 120 -OutFile (Join-Path $root 'electron.zip')
 if ((Get-FileHash (Join-Path $root 'electron.zip') -Algorithm SHA256).Hash -ne '911cf1d9f6f0af55971f53a3e316b5c22706eaba6c54095f976446932c3cfd82') { throw 'Wrong Electron archive' }
 $nsisZip=Join-Path $root 'nsis.zip'
 try { Invoke-WebRequest -UseBasicParsing -Uri 'https://downloads.sourceforge.net/project/nsis/NSIS%203/3.11/nsis-3.11.zip' -TimeoutSec 20 -OutFile $nsisZip } catch {}
 $nsisHash='c7d27f780ddb6cffb4730138cd1591e841f4b7edb155856901cdf5f214394fa1'
 if (!(Test-Path $nsisZip) -or (Get-FileHash $nsisZip -Algorithm SHA256).Hash -ne $nsisHash) {
  Invoke-WebRequest -UseBasicParsing -Uri 'https://distfiles.macports.org/nsis/nsis-3.11.zip' -TimeoutSec 30 -OutFile $nsisZip
 }
 if ((Get-FileHash $nsisZip -Algorithm SHA256).Hash -ne $nsisHash) { throw 'Wrong NSIS archive' }
 Expand-Archive -LiteralPath $nsisZip -DestinationPath (Join-Path $root 'compiler')
 $nsis=Get-ChildItem (Join-Path $root 'compiler') -Filter makensis.exe -Recurse | Select-Object -First 1
 if (!$nsis) { throw 'NSIS compiler missing' }
 python installer/prepare.py electron.zip
 if ($LASTEXITCODE -ne 0) { throw 'Runtime layout build failed' }
 & $nsis.FullName '/V2' '/NOCD' 'installer/setup.nsi'
 if ($LASTEXITCODE -ne 0) { throw 'Installer compilation failed' }
 $target=Join-Path $root 'StampaTagliandi-4inA4-1.6-Setup-x64.exe'
 $installed=Join-Path $env:LOCALAPPDATA 'Programs\StampaTagliandi4inA4'
 if (Test-Path -LiteralPath $installed) { throw 'Test installation directory already exists' }
 $p=Start-Process -FilePath $target -ArgumentList '/S' -Wait -PassThru
 if ($p.ExitCode -ne 0) { throw 'Setup returned non-zero exit status' }
 $program=Join-Path $installed 'StampaTagliandi.exe'
 $installedHtml=Join-Path $installed 'resources\app\index.html'
 if (!(Test-Path -LiteralPath $program) -or (Get-FileHash $installedHtml -Algorithm SHA256).Hash -ne 'fddd80d1aca34135d6d9f8a0606e6c37177f06743f745b5d13a72f98aaa811c1') { throw 'Installer changed the tested print engine' }
 $link=Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Stampa Tagliandi\Stampa Tagliandi.lnk'
 if (!(Test-Path -LiteralPath $link)) { throw 'Start menu shortcut missing' }
 $s=Join-Path $root 'smoke'
 New-Item -ItemType Directory -Path $s | Out-Null
 Copy-Item (Join-Path $root 'fixture.pdf') (Join-Path $s 'fixture.pdf')
 $env:STAMPA_TEST_ROOT=$s
 $env:CI='true'
 $proc=Start-Process -FilePath $program -ArgumentList '--verify-local' -PassThru
 if (!$proc.WaitForExit(55000)) { Stop-Process -Id $proc.Id -Force; throw 'Desktop smoke timeout' }
 if ($proc.ExitCode -ne 0 -or !(Test-Path -LiteralPath (Join-Path $s 'PASS.json'))) {
   if (Test-Path -LiteralPath (Join-Path $s 'FAIL.txt')) { Get-Content -LiteralPath (Join-Path $s 'FAIL.txt') }
   throw 'Installed desktop app did not pass'
 }
 $uninstaller=Join-Path $installed 'Rimuovi Stampa Tagliandi.exe'
 $u=Start-Process -FilePath $uninstaller -ArgumentList '/S' -PassThru -Wait
 if ($u.ExitCode -ne 0 -or (Test-Path -LiteralPath $program) -or (Test-Path -LiteralPath $link)) { throw 'Uninstall failed' }
 $out=Join-Path $env:RUNNER_TEMP 'stampa-desktop-output'
 New-Item -ItemType Directory -Path $out | Out-Null
 Copy-Item -LiteralPath $target -Destination $out
 Copy-Item -LiteralPath (Join-Path $s 'PASS.json') -Destination $out
 $sha=(Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant()
 $sha+'  '+(Split-Path -Leaf $target) | Set-Content -LiteralPath (Join-Path $out 'SHA256.txt') -Encoding ascii
 Write-Output "PASS Windows x64 setup, installed desktop app, PDF export and preview, no Internet requests, uninstall; SHA-256 $sha"
} finally { Pop-Location }
