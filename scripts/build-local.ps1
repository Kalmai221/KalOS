# Builds a dev ISO on this PC using an Arch Linux WSL distro.
# One-time setup (admin PowerShell, may need a reboot):  wsl --install archlinux
# The ISO goes to %USERPROFILE%\kalos-out (outside OneDrive, so it isn't synced), with the time in its
# name: it is built in a side folder, so an ISO a running VM booted from is never overwritten.
# Quick by default (bigger ISO). For a small, release-style ISO:  scripts\build-local.ps1 -Release
# Other ISOs:  -Variant installer or installer-cli (download while installing)  or  -Variant offline.  See scripts/build.sh.
param([switch]$Release, [ValidateSet('live', 'offline', 'installer', 'installer-cli')][string]$Variant = 'live')
$ErrorActionPreference = 'Stop'

$root = Split-Path $PSScriptRoot -Parent
$out  = Join-Path $env:USERPROFILE 'kalos-out'
$key  = Join-Path $env:USERPROFILE '.ssh\kalos_vm'

# SSH key used only to sync changes into your test VM.
if (-not (Test-Path $key)) {
    New-Item -ItemType Directory -Force (Split-Path $key) | Out-Null
    # '""' is how Windows PowerShell 5.1 passes an empty passphrase.
    ssh-keygen -q -t ed25519 -N '""' -C kalos-vm -f $key
    if ($LASTEXITCODE -ne 0) { throw 'ssh-keygen failed' }
}
Copy-Item "$key.pub" (Join-Path $root 'dev.pub') -Force
$staging = Join-Path $out 'building'
New-Item -ItemType Directory -Force $staging | Out-Null
Remove-Item (Join-Path $staging '*.iso') -ErrorAction SilentlyContinue  # left by an interrupted build

$linuxOut = wsl.exe -d archlinux -u root -- wslpath -a ($staging -replace '\\', '/')
if ($LASTEXITCODE -ne 0) { throw 'WSL distro "archlinux" is not available. Run: wsl --install archlinux' }

# A fresh Arch WSL distro has no package signing keys yet.
wsl.exe -d archlinux -u root -- bash -c 'pacman-key --list-keys 2>/dev/null | grep -q ^pub || { pacman-key --init && pacman-key --populate archlinux; }'
if ($LASTEXITCODE -ne 0) { throw 'could not set up pacman keys' }

$fast = if ($Release) { 0 } else { 1 }
wsl.exe -d archlinux -u root --cd $root -- env WORK=/var/tmp/kalos-work "OUT=$linuxOut" "FAST=$fast" "VARIANT=$Variant" EMBED_KALOS=1 bash scripts/build.sh
if ($LASTEXITCODE -ne 0) { throw "build failed (exit $LASTEXITCODE)" }
$built = Get-ChildItem (Join-Path $staging '*.iso') | Select-Object -First 1
if (-not $built) { throw 'the build finished but produced no ISO' }
$final = Join-Path $out ($built.Name -replace '-x86_64\.iso$', "-$(Get-Date -Format HHmm)-x86_64.iso")
Move-Item $built.FullName $final -Force
Write-Host "ISO is $final"
