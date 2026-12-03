# Creates (first run) the KalOS test VM, puts the newest ISO in it and starts it.
# Run again after a rebuild: it swaps in the new ISO. Power the VM off first.
$ErrorActionPreference = 'Stop'

$vbox = 'C:\Program Files\Oracle\VirtualBox\VBoxManage.exe'
$name = 'KalOS'

function Invoke-VBox {
    & $vbox @args
    if ($LASTEXITCODE -ne 0) { throw "VBoxManage $($args -join ' ') failed" }
}

$iso = Get-ChildItem (Join-Path $env:USERPROFILE 'kalos-out\*.iso') |
    Sort-Object LastWriteTime | Select-Object -Last 1
if (-not $iso) { throw 'No ISO found. Run scripts\build-local.ps1 first.' }

if (-not ((Invoke-VBox list vms) -match "^`"$name`" ")) {
    Invoke-VBox createvm --name $name --ostype ArchLinux_64 --register
    Invoke-VBox modifyvm $name --memory 6144 --cpus 4 --firmware efi `
        --graphicscontroller vmsvga --vram 128 --accelerate-3d off
    # SSH from this PC only: 127.0.0.1:2222 -> VM port 22.
    Invoke-VBox modifyvm $name --nic1 nat --nat-pf1 'ssh,tcp,127.0.0.1,2222,,22'
    # Serial port logged to a file, to keep kernel messages if the VM crashes.
    Invoke-VBox modifyvm $name --uart1 0x3F8 4 --uartmode1 file (Join-Path $env:USERPROFILE 'kalos-out\vm-serial.log')
    Invoke-VBox storagectl $name --name SATA --add sata --portcount 2
}

Invoke-VBox storageattach $name --storagectl SATA --port 0 --device 0 --type dvddrive --medium $iso.FullName
Invoke-VBox startvm $name
