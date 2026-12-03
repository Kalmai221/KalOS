# Pushes overlay/airootfs and any new packages/base.txt entries into the running
# live VM, so you don't need a new ISO for every change.
# Needs: an ISO from build-local.ps1, and VM port forwarding host 2222 -> guest 22.
# Changes live in RAM: after a VM reboot, run this again.
#   -RestartDesktop   log the live user out and back in, so Plasma reloads settings
# AUR packages and build.sh changes still need a rebuild. Deleted files stay until reboot.
param(
    [int]$Port = 2222,
    [switch]$RestartDesktop
)
$ErrorActionPreference = 'Stop'

$root = Split-Path $PSScriptRoot -Parent
$key  = Join-Path $env:USERPROFILE '.ssh\kalos_vm'
if (-not (Test-Path $key)) { throw 'No VM key yet. Run scripts\build-local.ps1 first.' }

# The live system gets a new host key on every boot, so don't remember it.
$opts = @('-i', $key, '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL', '-o', 'LogLevel=ERROR')

$packages = Get-Content (Join-Path $root 'packages\base.txt') |
    ForEach-Object { ($_ -replace '#.*', '').Trim() } |
    Where-Object { $_ }
$bad = $packages | Where-Object { $_ -notmatch '^[A-Za-z0-9@._+-]+$' }
if ($bad) { throw "Bad package name(s) in base.txt: $bad" }

$tar = Join-Path $env:TEMP 'kalos-overlay.tar'
& "$env:SystemRoot\System32\tar.exe" -cf $tar -C (Join-Path $root 'overlay\airootfs') .
if ($LASTEXITCODE -ne 0) { throw 'tar failed' }
scp @opts -P $Port $tar root@127.0.0.1:/tmp/overlay.tar
if ($LASTEXITCODE -ne 0) { throw 'Could not reach the VM. Is it booted, with port 2222 forwarded?' }

$steps = @(
    'set -e'
    'rm -rf /tmp/overlay && mkdir /tmp/overlay'
    'tar -xf /tmp/overlay.tar -C /tmp/overlay'
    # Don't copy Windows file modes or ownership; existing folders keep theirs.
    'cp -r --no-preserve=mode,ownership /tmp/overlay/. /'
    'if [ -f /etc/sudoers.d/10-wheel ]; then chmod 440 /etc/sudoers.d/10-wheel; fi'
    'if [ -d /tmp/overlay/etc/skel ]; then cp -r --no-preserve=mode,ownership /tmp/overlay/etc/skel/. /home/liveuser/; chown -R liveuser: /home/liveuser; fi'
    # The live system's writable space is small by default.
    'mount -o remount,size=4G /run/archiso/cowspace'
    "pacman -Sy --needed --noconfirm $($packages -join ' ')"
    'systemctl daemon-reload'
)
# The old session survives an SDDM restart, so end it first.
if ($RestartDesktop) { $steps += 'systemctl stop sddm', 'loginctl terminate-user liveuser || true', 'sleep 3', 'systemctl start sddm' }

ssh @opts -p $Port root@127.0.0.1 ($steps -join '; ')
if ($LASTEXITCODE -ne 0) { throw "sync failed (exit $LASTEXITCODE)" }
Write-Host 'VM updated.'
