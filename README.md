# KalOS ISO injector

You edit files here; CI injects them into the stock Arch ISO profile and builds bootable KalOS ISOs.

| ISO | Boots to | Gets KalOS from |
|---|---|---|
| `kalos` (live) | the KDE desktop, to try or install | the ISO: no internet needed |
| `kalos-offline` | the installer | the ISO: no internet needed |
| `kalos-installer` | the installer (small ISO) | downloads Arch and KalOS while installing |
| `kalos-installer-cli` | the text-mode installer (smallest) | downloads Arch and KalOS while installing |

Extra apps chosen during installation need internet with every ISO. The two installer ISOs install the version they were built as.

| You change | What it does |
|---|---|
| `overlay/` | Copied over the ISO profile. `overlay/airootfs/...` = files in the live system (`/etc`, `/usr`, ...). Put theme/config in `overlay/airootfs/etc/skel/` |
| `packages/base.txt` | Extra official-repo packages |
| `packages/aur.txt` | AUR packages (built in CI, optionally pinned to a commit) |
| `snapshot.date` | The Arch snapshot (YYYY/MM/DD) everything is pinned to |
| `config.env` | Name and branding |

## Offering an update to installed systems
1. Raise `VERSION` in `config.env` and describe the changes in `RELEASE_NOTES.md`.
   If installed systems need more than new files (a service enabled, a setting changed), add
   `migrations/<version>.sh` (or `<version>.before.sh`, run before the upgrade): see `migrations/README.md`.
2. Commit and push to `main`. Changing `VERSION` is what publishes: other pushes offer nothing.
3. The "Publish update" workflow makes a GitHub release, then attaches that version's four ISOs to it (about half an hour later). Installed PCs are told within a day and
   update from Settings > Software Update: it downloads while the PC is in use, then installs during a restart
   behind an "Updating KalOS" screen. Versions that must not be skipped go in `CHECKPOINTS` in `config.env`.

The update packages are not signed: whoever can publish releases of the repository can run code as
root on installed systems, so protect the GitHub account (two-factor sign-in).

## Moving to newer Arch packages
1. Change `snapshot.date` to a newer date (see https://archive.archlinux.org/repos/).
2. Push. CI upgrades everything together and rebuilds all AUR packages against it.
3. Check the ISO boots, then keep it. If it fails, revert the date.

Never pin single packages; always move the whole snapshot.

## Build
- **CI:** push to `main`, download the ISO from the workflow run's artifacts.
- **Locally (Docker):**
  `docker run --rm --privileged -v "$PWD":/src -w /src archlinux:latest bash scripts/build.sh` → ISO in `out/`. Add `-e VARIANT=offline` (or `installer`, `installer-cli`) for the other ISOs.

## Notes
- The ISO builds locally; the GitHub workflow is new and may need tweaks.
- If pacman errors about Landlock/sandbox in the container, add `DisableSandbox` under `[options]` in the container's `/etc/pacman.conf` and the profile's `pacman.conf`.
- Live user is `liveuser`, auto-login, passwordless sudo. Fine for a live ISO only.
- The graphical installer (`overlay/airootfs/usr/lib/kalos/install/`) erases a whole disk. Booting an installed system has not been tested yet.
- Rebrand fully before sharing: replace Arch logos/wallpapers.

## Local test VM (Windows)
1. Once: `wsl --install archlinux` and install VirtualBox.
2. `scripts\build-local.ps1` builds a dev ISO into `%USERPROFILE%\kalos-out`.
3. Boot it in a VM (Linux / Arch 64-bit, 4+ GB RAM, EFI on, 3D acceleration off; it froze the VM when on) with NAT port forwarding host 2222 -> guest 22.
4. After editing `overlay/` or `packages/base.txt`: `scripts\vm-sync.ps1 -RestartDesktop`.

Dev ISOs contain your SSH key (`dev.pub`); don't share them.
